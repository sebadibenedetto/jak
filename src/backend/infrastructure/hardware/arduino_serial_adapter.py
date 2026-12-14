"""ArduinoSerialAdapter: implementación de ISerialGateway sobre USB/pyserial.

Diseño:
  * pyserial es bloqueante → un hilo lector dedicado convierte bytes en líneas
    y las entrega al event loop de asyncio con `call_soon_threadsafe`.
  * Una orden a la vez: el ciclo completo "escribir comando → esperar ack" se
    serializa con un asyncio.Lock. El Uno tiene un buffer serie de 64 bytes y
    mientras emite IR (hasta ~150 ms) no lee el puerto: si le mandáramos otro
    ir_send en ese momento, perdería caracteres.
  * Correlación de respuestas por `id` (ack / err / ir_captured).
  * Reconexión automática con backoff si se desenchufa el USB.
"""
from __future__ import annotations

import asyncio
import itertools
import json
import logging
import threading
import time
from typing import Any

import serial
from serial.tools import list_ports

from application.dto.serial_messages import (
    AckMessage,
    ErrMessage,
    HelloMessage,
    IrCapturedMessage,
    IrLearnCancelCommand,
    IrLearnStartCommand,
    IrSendCommand,
    PingCommand,
)
from domain.exceptions import HardwareError
from domain.ports import ISerialGateway, StatusHandler, TelemetryHandler
from domain.value_objects import IRSignal

logger = logging.getLogger(__name__)

ACK_TIMEOUT_S = 4.0
LEARN_TIMEOUT_S = 20.0           # firmware: 15 s + margen
SEND_TIMEOUT_PER_PULSE_S = 0.002  # tramas largas tardan más en transmitirse por USB y por IR
HELLO_WAIT_S = 3.0               # el Arduino se reinicia al abrir el puerto (DTR)
RECONNECT_MIN_S = 1.0
RECONNECT_MAX_S = 30.0
ARDUINO_USB_VIDS = {0x2341, 0x2A03, 0x1A86, 0x0403, 0x10C4}  # Arduino, clones CH340, FTDI, CP210x


def find_arduino_port() -> str | None:
    """Busca un puerto cuyo VID USB coincida con placas Arduino o conversores comunes."""
    for port in list_ports.comports():
        if port.vid in ARDUINO_USB_VIDS:
            return port.device
    return None


class ArduinoSerialAdapter(ISerialGateway):
    def __init__(self, port: str = "auto", baud_rate: int = 115200) -> None:
        self._configured_port = port
        self._baud_rate = baud_rate
        self._serial: serial.Serial | None = None
        self._port_in_use: str | None = None
        self._hello: HelloMessage | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._supervisor: asyncio.Task[None] | None = None
        self._reader_thread: threading.Thread | None = None
        self._disconnected = asyncio.Event()
        self._write_lock = asyncio.Lock()
        self._command_lock = asyncio.Lock()
        # Cada pedido tiene su cola: ir_learn_start recibe 2 respuestas (ack y luego ir_captured).
        self._pending: dict[int, asyncio.Queue[dict[str, Any]]] = {}
        self._ids = itertools.count(1)
        self._running = False
        self._on_telemetry: TelemetryHandler | None = None
        self._on_status: StatusHandler | None = None

    # ------------------------------------------------------------ propiedades
    @property
    def is_connected(self) -> bool:
        return self._serial is not None and self._serial.is_open and not self._disconnected.is_set()

    @property
    def device_info(self) -> dict[str, Any]:
        info: dict[str, Any] = {"connected": self.is_connected, "port": self._port_in_use}
        if self._hello is not None:
            info.update(fw=self._hello.fw, board=self._hello.board, max_pulses=self._hello.max_pulses)
        return info

    def set_handlers(self, on_telemetry: TelemetryHandler, on_status: StatusHandler) -> None:
        self._on_telemetry = on_telemetry
        self._on_status = on_status

    # ------------------------------------------------------------ ciclo de vida
    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._running = True
        self._supervisor = asyncio.create_task(self._supervise(), name="arduino-supervisor")

    async def stop(self) -> None:
        self._running = False
        if self._supervisor is not None:
            self._supervisor.cancel()
            try:
                await self._supervisor
            except asyncio.CancelledError:
                pass
        self._close_port()

    async def _supervise(self) -> None:
        """Mantiene viva la conexión: abre, espera desconexión, reintenta con backoff."""
        delay = RECONNECT_MIN_S
        while self._running:
            try:
                await self._open()
                delay = RECONNECT_MIN_S
                await self._emit_status()
                await self._disconnected.wait()
            except (serial.SerialException, OSError, HardwareError) as exc:
                logger.warning("Arduino no disponible (%s). Reintento en %.0f s", exc, delay)
            self._close_port()
            await self._emit_status()
            await asyncio.sleep(delay)
            delay = min(delay * 2, RECONNECT_MAX_S)

    async def _open(self) -> None:
        port = self._configured_port
        if port == "auto":
            port = await asyncio.to_thread(find_arduino_port)
            if port is None:
                raise HardwareError("not_found", "No se encontró ningún Arduino por USB")
        self._disconnected.clear()
        self._hello = None
        self._serial = await asyncio.to_thread(serial.Serial, port, self._baud_rate, timeout=0.2)
        self._port_in_use = port
        self._reader_thread = threading.Thread(target=self._read_loop, name="arduino-reader", daemon=True)
        self._reader_thread.start()
        logger.info("Puerto %s abierto, esperando saludo del firmware...", port)

        deadline = time.monotonic() + HELLO_WAIT_S
        while self._hello is None and time.monotonic() < deadline:
            await asyncio.sleep(0.1)
        if self._hello is None:
            # El Arduino pudo no reiniciarse (algunos clones / Mega con capacitor): probamos ping.
            await self._request(PingCommand(id=next(self._ids)), ACK_TIMEOUT_S)
        logger.info("Arduino listo en %s: %s", port, self.device_info)

    def _close_port(self) -> None:
        self._disconnected.set()
        if self._serial is not None:
            try:
                self._serial.close()
            except serial.SerialException:
                pass
        self._serial = None
        for replies in self._pending.values():
            replies.put_nowait({"type": "err", "code": "disconnected", "detail": "Se perdió la conexión con el Arduino"})
        self._pending.clear()

    # ------------------------------------------------------------ lectura (hilo)
    def _read_loop(self) -> None:
        serial_port = self._serial
        buffer = bytearray()
        while self._running and serial_port is not None and serial_port.is_open:
            try:
                chunk = serial_port.read(512)
            except (serial.SerialException, OSError, TypeError):
                break
            if not chunk:
                continue
            buffer.extend(chunk)
            while (newline := buffer.find(b"\n")) >= 0:
                line = bytes(buffer[:newline]).decode("utf-8", errors="replace").strip()
                del buffer[: newline + 1]
                if line and self._loop is not None:
                    self._loop.call_soon_threadsafe(self._handle_line, line)
        if self._loop is not None and self._running:
            self._loop.call_soon_threadsafe(self._disconnected.set)

    def _handle_line(self, line: str) -> None:
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            logger.debug("Línea no JSON ignorada: %s", line[:120])
            return
        if not isinstance(message, dict):
            return

        kind = message.get("type")
        if kind == "hello":
            self._hello = HelloMessage.model_validate(message)
            return
        if kind == "telemetry":
            if self._on_telemetry is not None:
                asyncio.ensure_future(self._on_telemetry(message))
            return
        if kind in {"ack", "err", "ir_captured"}:
            request_id = message.get("id")
            replies = self._pending.get(request_id) if isinstance(request_id, int) else None
            if replies is not None:
                replies.put_nowait(message)
            elif kind == "err":
                logger.warning("Error del Arduino: %s", message)
            return
        logger.debug("Mensaje desconocido: %s", message)

    async def _emit_status(self) -> None:
        if self._on_status is not None:
            await self._on_status(self.device_info)

    # ------------------------------------------------------------ escritura
    async def _write(self, payload: bytes) -> None:
        if not self.is_connected or self._serial is None:
            raise HardwareError("disconnected", "El Arduino no está conectado")
        async with self._write_lock:
            try:
                await asyncio.to_thread(self._write_blocking, payload)
            except (serial.SerialException, OSError) as exc:
                self._disconnected.set()
                raise HardwareError("disconnected", str(exc)) from exc

    def _write_blocking(self, payload: bytes) -> None:
        assert self._serial is not None
        self._serial.write(payload)
        self._serial.flush()

    async def _request(
        self, command: PingCommand | IrLearnStartCommand | IrLearnCancelCommand | IrSendCommand, timeout_s: float
    ) -> dict[str, Any]:
        """Envía y espera la PRIMERA respuesta con ese id (ack o err)."""
        replies: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._pending[command.id] = replies
        try:
            async with self._command_lock:
                await self._write(command.to_line())
                return await self._next_reply(
                    replies, timeout_s, "timeout", f"El Arduino no respondió a '{command.cmd}'"
                )
        finally:
            self._pending.pop(command.id, None)

    @staticmethod
    async def _next_reply(
        replies: asyncio.Queue[dict[str, Any]], timeout_s: float, timeout_code: str, timeout_detail: str
    ) -> dict[str, Any]:
        try:
            reply = await asyncio.wait_for(replies.get(), timeout_s)
        except TimeoutError as exc:
            raise HardwareError(timeout_code, timeout_detail) from exc
        if reply.get("type") == "err":
            error = ErrMessage.model_validate(reply)
            raise HardwareError(error.code, error.detail)
        return reply

    # ------------------------------------------------------------ casos IR
    async def learn_ir(self) -> tuple[IRSignal, str]:
        request_id = next(self._ids)
        # El Arduino responde con el MISMO id dos veces: primero ack y, cuando el
        # usuario presiona el botón, ir_captured (o err ir_timeout / ir_overflow).
        replies: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._pending[request_id] = replies
        try:
            async with self._command_lock:  # solo el arranque; la espera de la captura no bloquea otros envíos
                await self._write(IrLearnStartCommand(id=request_id).to_line())
                AckMessage.model_validate(
                    await self._next_reply(replies, ACK_TIMEOUT_S, "timeout", "El Arduino no confirmó el aprendizaje")
                )
            reply = await self._next_reply(
                replies, LEARN_TIMEOUT_S, "ir_timeout", "No se recibió ninguna señal a tiempo"
            )
        except asyncio.CancelledError:
            await self.cancel_learning()
            raise
        finally:
            self._pending.pop(request_id, None)

        captured = IrCapturedMessage.model_validate(reply)
        return IRSignal.from_list(captured.freq, captured.data), captured.decoded

    async def cancel_learning(self) -> None:
        if self.is_connected:
            try:
                await self._request(IrLearnCancelCommand(id=next(self._ids)), ACK_TIMEOUT_S)
            except HardwareError as exc:
                logger.debug("Cancelación de aprendizaje falló: %s", exc)

    async def send_ir(self, signal: IRSignal) -> None:
        max_pulses = self._hello.max_pulses if self._hello else None
        if max_pulses is not None and signal.pulse_count > max_pulses:
            raise HardwareError(
                "ir_too_long", f"La trama tiene {signal.pulse_count} pulsos y la placa admite {max_pulses}"
            )
        timeout_s = ACK_TIMEOUT_S + signal.pulse_count * SEND_TIMEOUT_PER_PULSE_S
        command = IrSendCommand(id=next(self._ids), freq=signal.frequency_khz, data=list(signal.pulses))
        await self._request(command, timeout_s)

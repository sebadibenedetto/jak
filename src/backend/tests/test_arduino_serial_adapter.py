"""Test del ArduinoSerialAdapter contra un "Arduino virtual" (canal en memoria con la interfaz de pyserial).

Verifica el contrato NDJSON real (mismos bytes que emite el firmware) sin hardware.
"""
from __future__ import annotations

import asyncio
import json
import threading

import pytest

from domain.exceptions import HardwareError
from domain.value_objects import IRSignal
from infrastructure.hardware import arduino_serial_adapter as adapter_module
from infrastructure.hardware.arduino_serial_adapter import ArduinoSerialAdapter


class VirtualArduino:
    """Responde como el firmware: lee comandos y escribe respuestas en el mismo canal."""

    def __init__(self) -> None:
        self.host_side, self.device_side = _pipe_pair()
        self.received: list[dict] = []
        self.learn_reply: dict | None = None
        threading.Thread(target=self._run, daemon=True).start()
        self._write({"type": "hello", "fw": "1.0.0", "board": "uno", "max_pulses": 199})

    def _write(self, message: dict) -> None:
        self.device_side.write((json.dumps(message, separators=(",", ":")) + "\n").encode())

    def telemetry(self) -> None:
        self._write({"type": "telemetry", "co2": 620, "temp": 23.4, "hum": 48.2})

    def _run(self) -> None:
        buffer = b""
        while True:
            chunk = self.device_side.read(256)
            if not chunk:
                continue
            buffer += chunk
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                command = json.loads(line)
                self.received.append(command)
                request_id = command["id"]
                if command["cmd"] == "ir_learn_start":
                    self._write({"type": "ack", "cmd": "ir_learn_start", "id": request_id})
                    reply = self.learn_reply or {
                        "type": "ir_captured", "protocol": "RAW", "decoded": "NEC", "id": request_id,
                        "freq": 38, "data": [9000, 4500, 560, 1690, 560],
                    }
                    self._write({**reply, "id": request_id})
                elif command["cmd"] == "ir_send":
                    self._write({"type": "ack", "cmd": "ir_send", "id": request_id})
                else:
                    self._write({"type": "ack", "cmd": command["cmd"], "id": request_id})


class _PipeEnd:
    """Extremo de un canal bidireccional en memoria con la interfaz mínima de serial.Serial."""

    def __init__(self, incoming: "_ByteQueue", outgoing: "_ByteQueue") -> None:
        self._incoming = incoming
        self._outgoing = outgoing
        self.is_open = True

    def read(self, size: int) -> bytes:
        return self._incoming.get(size, timeout=0.05)

    def write(self, data: bytes) -> int:
        self._outgoing.put(data)
        return len(data)

    def flush(self) -> None:
        return None

    def close(self) -> None:
        self.is_open = False


class _ByteQueue:
    def __init__(self) -> None:
        self._data = bytearray()
        self._condition = threading.Condition()

    def put(self, data: bytes) -> None:
        with self._condition:
            self._data.extend(data)
            self._condition.notify_all()

    def get(self, size: int, timeout: float) -> bytes:
        with self._condition:
            if not self._data:
                self._condition.wait(timeout)
            chunk = bytes(self._data[:size])
            del self._data[:size]
            return chunk


def _pipe_pair() -> tuple[_PipeEnd, _PipeEnd]:
    to_device, to_host = _ByteQueue(), _ByteQueue()
    return _PipeEnd(to_host, to_device), _PipeEnd(to_device, to_host)


@pytest.fixture
async def connected(monkeypatch):
    device = VirtualArduino()
    monkeypatch.setattr(adapter_module.serial, "Serial", lambda *args, **kwargs: device.host_side)
    adapter = ArduinoSerialAdapter(port="VIRTUAL")
    telemetry: list[dict] = []

    async def on_telemetry(message: dict) -> None:
        telemetry.append(message)

    async def on_status(_: dict) -> None:
        return None

    adapter.set_handlers(on_telemetry, on_status)
    await adapter.start()
    for _ in range(50):
        if adapter.is_connected and adapter.device_info.get("board"):
            break
        await asyncio.sleep(0.05)
    yield adapter, device, telemetry
    await adapter.stop()


async def test_hello_telemetry_learn_and_send(connected) -> None:
    adapter, device, telemetry = connected
    assert adapter.device_info["max_pulses"] == 199

    device.telemetry()
    await asyncio.sleep(0.2)
    assert telemetry == [{"type": "telemetry", "co2": 620, "temp": 23.4, "hum": 48.2}]

    signal, decoded = await adapter.learn_ir()
    assert decoded == "NEC" and signal.pulses == (9000, 4500, 560, 1690, 560)

    await adapter.send_ir(signal)
    sent = device.received[-1]
    assert sent == {"cmd": "ir_send", "id": sent["id"], "freq": 38, "data": [9000, 4500, 560, 1690, 560]}


async def test_learning_error_is_translated(connected) -> None:
    adapter, device, _ = connected
    device.learn_reply = {"type": "err", "cmd": "ir_learn_start", "code": "ir_overflow", "detail": "usar Mega"}
    with pytest.raises(HardwareError) as error:
        await adapter.learn_ir()
    assert error.value.code == "ir_overflow"


async def test_rejects_frames_longer_than_board_buffer(connected) -> None:
    adapter, _, _ = connected
    with pytest.raises(HardwareError) as error:
        await adapter.send_ir(IRSignal.from_list(38, [500] * 201))
    assert error.value.code == "ir_too_long"

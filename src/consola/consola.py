#!/usr/bin/env python3
"""
Consola MVP — Central de Confort y Salud Ambiental (Fase 2).

Valida el hardware ANTES de construir la web:
  1. Ver lecturas en vivo de CO2, temperatura y humedad.
  2. Grabar un botón de un control remoto físico y guardarlo en un JSON local.
  3. Re-emitir un botón guardado y comprobar que el equipo responde.

Uso:
  python consola.py --port COM3            (Windows)
  python consola.py --port /dev/ttyACM0    (Linux / Raspberry Pi)
  python consola.py --list                 (lista los puertos disponibles)

Dependencia única: pyserial  (pip install pyserial)
"""
from __future__ import annotations

import argparse
import itertools
import json
import queue
import sys
import threading
import time
from pathlib import Path
from typing import Any

import serial
from serial.tools import list_ports

BAUD_RATE = 115200
DEFAULT_BUTTONS_FILE = Path(__file__).with_name("botones.json")
LEARN_TIMEOUT_S = 20.0  # algo más que el timeout del firmware (15 s)
ACK_TIMEOUT_S = 5.0


class ArduinoLink:
    """Conexión NDJSON con el Arduino: un hilo lee líneas y las encola."""

    def __init__(self, port: str, baud_rate: int = BAUD_RATE) -> None:
        # Abrir el puerto reinicia el Arduino (DTR): esperamos el "hello".
        self._serial = serial.Serial(port, baud_rate, timeout=0.2)
        self._messages: queue.Queue[dict[str, Any]] = queue.Queue()
        self._ids = itertools.count(1)
        self._running = True
        self._write_lock = threading.Lock()
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()
        self.hello: dict[str, Any] | None = None

    # ------------------------------------------------------------------ lectura
    def _read_loop(self) -> None:
        buffer = b""
        while self._running:
            try:
                chunk = self._serial.read(256)
            except serial.SerialException as exc:
                print(f"\n[!] Se perdió la conexión serie: {exc}")
                self._running = False
                return
            if not chunk:
                continue
            buffer += chunk
            while b"\n" in buffer:
                raw_line, buffer = buffer.split(b"\n", 1)
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                try:
                    message = json.loads(line)
                except json.JSONDecodeError:
                    print(f"\n[?] Línea no JSON ignorada: {line[:80]}")
                    continue
                if isinstance(message, dict):
                    self._messages.put(message)

    def wait_hello(self, timeout_s: float = 4.0) -> None:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            message = self.next_message(timeout_s=0.3)
            if message and message.get("type") == "hello":
                self.hello = message
                return

    def next_message(self, timeout_s: float) -> dict[str, Any] | None:
        try:
            return self._messages.get(timeout=timeout_s)
        except queue.Empty:
            return None

    def drain(self) -> None:
        while not self._messages.empty():
            self._messages.get_nowait()

    # ---------------------------------------------------------------- escritura
    def send(self, command: str, **fields: Any) -> int:
        request_id = next(self._ids)
        payload = {"cmd": command, "id": request_id, **fields}
        line = json.dumps(payload, separators=(",", ":")) + "\n"
        with self._write_lock:
            self._serial.write(line.encode("ascii"))
            self._serial.flush()
        return request_id

    def wait_reply(self, request_id: int, accepted_types: set[str], timeout_s: float) -> dict[str, Any] | None:
        """Espera un mensaje con ese id; muestra la telemetría que llegue mientras tanto."""
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            message = self.next_message(timeout_s=0.2)
            if message is None:
                continue
            if message.get("id") == request_id and message.get("type") in accepted_types | {"err"}:
                return message
        return None

    def close(self) -> None:
        self._running = False
        self._reader.join(timeout=1)
        self._serial.close()


# ---------------------------------------------------------------------- botones
def load_buttons(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_buttons(path: Path, buttons: dict[str, dict[str, Any]]) -> None:
    path.write_text(json.dumps(buttons, indent=2, ensure_ascii=False), encoding="utf-8")


# ------------------------------------------------------------------ indicadores
def co2_label(ppm: int) -> str:
    if ppm < 1000:
        return "🟢 Aire óptimo"
    if ppm < 1400:
        return "🟡 Conviene ventilar 5 minutos"
    return "🔴 ¡Ventilá ya!"


# ------------------------------------------------------------------------ menús
def show_live_readings(link: ArduinoLink) -> None:
    print("\nLecturas en vivo (el SCD40 entrega un dato cada ~5 s). Ctrl+C para volver.\n")
    link.drain()
    try:
        while True:
            message = link.next_message(timeout_s=1.0)
            if message is None:
                continue
            kind = message.get("type")
            stamp = time.strftime("%H:%M:%S")
            if kind == "telemetry" and "node" not in message:
                ppm = int(message["co2"])
                print(f"{stamp}  CO₂ {ppm:5d} ppm  |  {message['temp']:5.1f} °C  |  "
                      f"{message['hum']:5.1f} %HR  →  {co2_label(ppm)}")
            elif kind == "telemetry":
                humidity = message.get("hum")
                humidity_text = f"{humidity:5.1f} %HR" if humidity is not None else "   -- %HR"
                print(f"{stamp}  [LoRa {message['node']}] {message['temp']:5.1f} °C | "
                      f"{humidity_text} | RSSI {message.get('rssi')} dBm")
            elif kind == "err":
                print(f"{stamp}  [ERROR] {message.get('code')}: {message.get('detail')}")
    except KeyboardInterrupt:
        print()


def learn_button(link: ArduinoLink, buttons_file: Path) -> None:
    name = input("\nNombre del botón (ej. 'Aire Living - Frío 24'): ").strip()
    if not name:
        print("Nombre vacío: cancelado.")
        return
    link.drain()
    request_id = link.send("ir_learn_start")
    ack = link.wait_reply(request_id, {"ack"}, ACK_TIMEOUT_S)
    if ack is None or ack.get("type") != "ack":
        print(f"El Arduino no aceptó el modo aprendizaje: {ack}")
        return
    print("👉 Apuntá el control al receptor KY-022 (a 5–30 cm) y presioná el botón UNA vez...")
    reply = link.wait_reply(request_id, {"ir_captured"}, LEARN_TIMEOUT_S)
    if reply is None:
        print("No llegó respuesta del Arduino.")
        return
    if reply["type"] == "err":
        print(f"✗ {reply.get('code')}: {reply.get('detail')}")
        return

    pulses: list[int] = reply["data"]
    print(f"✓ ¡Señal capturada! {len(pulses)} pulsos · protocolo detectado: {reply.get('decoded')}")
    print(f"  Primeros pulsos (µs): {pulses[:8]}")
    buttons = load_buttons(buttons_file)
    buttons[name] = {"freq": reply.get("freq", 38), "data": pulses, "decoded": reply.get("decoded")}
    save_buttons(buttons_file, buttons)
    print(f"  Guardado en {buttons_file.name}.")


def send_button(link: ArduinoLink, buttons_file: Path) -> None:
    buttons = load_buttons(buttons_file)
    if not buttons:
        print("\nTodavía no grabaste ningún botón (opción 2).")
        return
    names = list(buttons)
    print()
    for index, name in enumerate(names, start=1):
        print(f"  {index}. {name}  ({len(buttons[name]['data'])} pulsos)")
    choice = input("¿Qué botón emitimos? ").strip()
    if not choice.isdigit() or not 1 <= int(choice) <= len(names):
        print("Opción inválida.")
        return
    button = buttons[names[int(choice) - 1]]
    max_pulses = (link.hello or {}).get("max_pulses")
    if max_pulses is not None and len(button["data"]) > max_pulses:
        print(f"⚠ La trama tiene {len(button['data'])} pulsos y esta placa admite {max_pulses}.")
    link.drain()
    request_id = link.send("ir_send", freq=button["freq"], data=button["data"])
    reply = link.wait_reply(request_id, {"ack"}, ACK_TIMEOUT_S)
    if reply and reply["type"] == "ack":
        print("✓ Señal emitida. ¿Respondió el equipo? (pitido, display, LED)")
    else:
        print(f"✗ Falló la emisión: {reply}")


def ping(link: ArduinoLink) -> None:
    started = time.perf_counter()
    request_id = link.send("ping")
    reply = link.wait_reply(request_id, {"ack"}, ACK_TIMEOUT_S)
    elapsed_ms = (time.perf_counter() - started) * 1000
    print(f"\nRespuesta: {reply}  ({elapsed_ms:.0f} ms)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Consola de pruebas de la Central de Confort")
    parser.add_argument("--port", help="Puerto serie (COM3 o /dev/ttyACM0)")
    parser.add_argument("--list", action="store_true", help="Listar puertos serie y salir")
    parser.add_argument("--file", type=Path, default=DEFAULT_BUTTONS_FILE, help="JSON de botones")
    args = parser.parse_args()

    if args.list or not args.port:
        print("Puertos disponibles:")
        for port in list_ports.comports():
            print(f"  {port.device:15s} {port.description}")
        return 0 if args.list else 1

    link = ArduinoLink(args.port)
    link.wait_hello()
    if link.hello:
        print(f"Conectado: firmware {link.hello['fw']} en placa '{link.hello['board']}' "
              f"(máx. {link.hello['max_pulses']} pulsos IR)")
    else:
        print("⚠ No llegó el saludo 'hello'. ¿Puerto correcto? ¿115200 baudios? Seguimos igual.")

    actions = {"1": show_live_readings, "4": ping}
    try:
        while True:
            print("\n=== Central de Confort — Consola MVP ===")
            print("  1. Ver lecturas en vivo")
            print("  2. Grabar un botón del control remoto")
            print("  3. Emitir un botón guardado")
            print("  4. Ping al Arduino")
            print("  0. Salir")
            option = input("> ").strip()
            if option == "0":
                break
            if option == "2":
                learn_button(link, args.file)
            elif option == "3":
                send_button(link, args.file)
            elif option in actions:
                actions[option](link)
            else:
                print("Opción inválida.")
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        link.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

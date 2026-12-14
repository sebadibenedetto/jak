"""SimulatedGateway: un "Arduino de mentira" para desarrollar la web sin hardware.

Se activa con SERIAL_PORT=simulator. Genera telemetría realista (CO2 que sube
con la gente en casa y baja al ventilar) y simula el aprendizaje IR.
Es la prueba viviente de Puertos y Adaptadores: el resto del sistema no se entera.
"""
from __future__ import annotations

import asyncio
import math
import random
from typing import Any

from domain.exceptions import HardwareError
from domain.ports import ISerialGateway, StatusHandler, TelemetryHandler
from domain.value_objects import IRSignal

TELEMETRY_INTERVAL_S = 5.0
LORA_INTERVAL_S = 30.0
LEARN_DELAY_S = 2.5


def fake_nec_frame(command_byte: int) -> list[int]:
    """Trama NEC sintética (9 ms + 4,5 ms + 32 bits + stop) para el simulador."""
    pulses = [9000, 4500]
    payload = [0x00, 0xFF, command_byte, command_byte ^ 0xFF]
    for byte in payload:
        for bit in range(8):
            pulses += [560, 1690 if (byte >> bit) & 1 else 560]
    pulses.append(560)
    return pulses


class SimulatedGateway(ISerialGateway):
    def __init__(self) -> None:
        self._on_telemetry: TelemetryHandler | None = None
        self._on_status: StatusHandler | None = None
        self._tasks: list[asyncio.Task[None]] = []
        self._learning: asyncio.Task[tuple[IRSignal, str]] | None = None
        self._co2 = 650.0
        self._tick = 0

    @property
    def is_connected(self) -> bool:
        return True

    @property
    def device_info(self) -> dict[str, Any]:
        return {"connected": True, "fw": "sim", "board": "simulator", "max_pulses": 749, "port": "simulator"}

    def set_handlers(self, on_telemetry: TelemetryHandler, on_status: StatusHandler) -> None:
        self._on_telemetry = on_telemetry
        self._on_status = on_status

    async def start(self) -> None:
        self._tasks = [
            asyncio.create_task(self._main_sensor_loop()),
            asyncio.create_task(self._lora_loop()),
        ]
        if self._on_status:
            await self._on_status(self.device_info)

    async def stop(self) -> None:
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)

    async def _main_sensor_loop(self) -> None:
        while True:
            self._tick += 1
            # Ciclo de ~20 min: acumula CO2 y "alguien ventila" al pasar 1500 ppm.
            self._co2 += random.uniform(5, 25)
            if self._co2 > 1500:
                self._co2 = 600
            temperature = 23.5 + 1.5 * math.sin(self._tick / 60) + random.uniform(-0.1, 0.1)
            humidity = 48 + 4 * math.cos(self._tick / 80) + random.uniform(-0.3, 0.3)
            if self._on_telemetry:
                await self._on_telemetry(
                    {"type": "telemetry", "co2": int(self._co2), "temp": round(temperature, 1), "hum": round(humidity, 1)}
                )
            await asyncio.sleep(TELEMETRY_INTERVAL_S)

    async def _lora_loop(self) -> None:
        while True:
            await asyncio.sleep(LORA_INTERVAL_S)
            if self._on_telemetry:
                await self._on_telemetry(
                    {
                        "type": "telemetry",
                        "node": "dormitorio",
                        "temp": round(21 + random.uniform(-0.4, 0.4), 1),
                        "hum": round(55 + random.uniform(-1, 1), 1),
                        "rssi": random.randint(-95, -70),
                    }
                )

    async def learn_ir(self) -> tuple[IRSignal, str]:
        await asyncio.sleep(LEARN_DELAY_S)  # "el usuario presiona el botón"
        if random.random() < 0.1:
            raise HardwareError("ir_timeout", "No se recibió ninguna señal a tiempo (simulado)")
        return IRSignal.from_list(38, fake_nec_frame(random.randint(0, 255))), "NEC"

    async def cancel_learning(self) -> None:
        return None

    async def send_ir(self, signal: IRSignal) -> None:
        await asyncio.sleep(signal.duration_ms / 1000 + 0.05)

"""Puerto ISerialGateway: lo que el negocio necesita del hardware, sin saber cómo.

Hoy lo implementa un Arduino por USB; mañana podría ser Ethernet W5500 o MQTT.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from typing import Any

from domain.value_objects.ir_signal import IRSignal

# El adaptador entrega cada mensaje de telemetría ya parseado (dict del contrato NDJSON).
TelemetryHandler = Callable[[dict[str, Any]], Awaitable[None]]
StatusHandler = Callable[[dict[str, Any]], Awaitable[None]]


class ISerialGateway(ABC):
    @property
    @abstractmethod
    def is_connected(self) -> bool:
        raise NotImplementedError

    @property
    @abstractmethod
    def device_info(self) -> dict[str, Any]:
        """Datos del saludo 'hello' (fw, board, max_pulses) + estado de conexión."""

    @abstractmethod
    def set_handlers(self, on_telemetry: TelemetryHandler, on_status: StatusHandler) -> None:
        raise NotImplementedError

    @abstractmethod
    async def start(self) -> None:
        raise NotImplementedError

    @abstractmethod
    async def stop(self) -> None:
        raise NotImplementedError

    @abstractmethod
    async def learn_ir(self) -> tuple[IRSignal, str]:
        """Espera a que el usuario presione un botón. Devuelve (señal, protocolo detectado).

        Lanza HardwareError(code='ir_timeout' | 'ir_overflow' | 'disconnected' | 'timeout').
        """

    @abstractmethod
    async def cancel_learning(self) -> None:
        raise NotImplementedError

    @abstractmethod
    async def send_ir(self, signal: IRSignal) -> None:
        """Emite la señal. Lanza HardwareError si el Arduino la rechaza o no responde."""

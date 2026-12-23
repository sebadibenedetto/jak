"""Puerto ISerialGateway: lo que el negocio necesita del hardware, sin saber cómo.

Hoy lo implementa un Arduino por USB con un transceptor YS-IRTM (NEC); mañana
podría ser Ethernet W5500, MQTT u otro módulo infrarrojo.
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
        """Datos del saludo 'hello' (fw, board, ir) + estado de conexión."""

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
    async def learn_ir(self) -> IRSignal:
        """Espera a que el usuario presione un botón y devuelve el código NEC recibido.

        Lanza HardwareError(code='ir_timeout' | 'disconnected' | 'timeout').
        """

    @abstractmethod
    async def cancel_learning(self) -> None:
        raise NotImplementedError

    @abstractmethod
    async def send_ir(self, signal: IRSignal) -> None:
        """Emite la señal. Lanza HardwareError si el Arduino la rechaza o no responde."""

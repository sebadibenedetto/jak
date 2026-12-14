"""Entidad RemoteCommand: un botón aprendido de un control remoto."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from domain.exceptions import InvalidValueError
from domain.value_objects.ir_signal import IRSignal


@dataclass
class RemoteCommand:
    id: int | None
    appliance_id: int
    name: str
    signal: IRSignal
    created_at: datetime

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        if not self.name or len(self.name) > 30:
            raise InvalidValueError("El nombre del botón debe tener entre 1 y 30 caracteres")

"""Entidad Appliance: un equipo controlable por infrarrojo (ej. "Aire Living")."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from domain.exceptions import InvalidValueError


@dataclass
class Appliance:
    id: int | None
    name: str
    room: str
    last_command_name: str | None = None
    last_command_at: datetime | None = None

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        self.room = self.room.strip()
        if not self.name or len(self.name) > 40:
            raise InvalidValueError("El nombre del equipo debe tener entre 1 y 40 caracteres")
        if not self.room or len(self.room) > 40:
            raise InvalidValueError("El ambiente debe tener entre 1 y 40 caracteres")

    def register_command(self, command_name: str, sent_at: datetime) -> None:
        """Último estado conocido: el IR es unidireccional, recordamos qué mandamos."""
        self.last_command_name = command_name
        self.last_command_at = sent_at

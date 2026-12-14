"""Entidad ClimateRule: automatización Verano (frío) / Invierno (calor)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from domain.exceptions import InvalidValueError
from domain.value_objects.temperature_range import TemperatureRange


class ClimateMode(str, Enum):
    COOL = "cool"  # verano: enciende si hace calor
    HEAT = "heat"  # invierno: enciende si hace frío


class ClimateAction(str, Enum):
    TURN_ON = "turn_on"
    TURN_OFF = "turn_off"


@dataclass
class ClimateRule:
    id: int | None
    name: str
    mode: ClimateMode
    enabled: bool
    sensor_source: str               # "main" o un nodo LoRa (aire en otra habitación)
    temperature: TemperatureRange
    on_command_id: int               # ej. "Frío 24°"
    off_command_id: int              # ej. "Apagar"
    min_cycle_minutes: int = 10      # anti-short-cycling del compresor
    # --- estado (memoria de la regla) ---
    is_on: bool = False
    last_switch_at: datetime | None = None

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        if not self.name:
            raise InvalidValueError("La regla necesita un nombre")
        if not 3 <= self.min_cycle_minutes <= 120:
            raise InvalidValueError("El tiempo mínimo entre ciclos debe estar entre 3 y 120 minutos")

    def decide(self, temperature_celsius: float, now: datetime) -> ClimateAction | None:
        """Devuelve la acción a tomar (o None). Pura lógica: sin IR, sin base de datos."""
        if not self.enabled:
            return None

        if self.mode is ClimateMode.COOL:
            wants_on = self.temperature.is_above(temperature_celsius)
            wants_off = self.temperature.is_below(temperature_celsius)
        else:
            wants_on = self.temperature.is_below(temperature_celsius)
            wants_off = self.temperature.is_above(temperature_celsius)

        if wants_on and not self.is_on:
            action = ClimateAction.TURN_ON
        elif wants_off and self.is_on:
            action = ClimateAction.TURN_OFF
        else:
            return None  # dentro de la banda muerta, o ya está en el estado deseado

        if self.last_switch_at is not None:
            elapsed_minutes = (now - self.last_switch_at).total_seconds() / 60
            if elapsed_minutes < self.min_cycle_minutes:
                return None  # protegemos el compresor: esperamos
        return action

    def apply(self, action: ClimateAction, now: datetime) -> None:
        self.is_on = action is ClimateAction.TURN_ON
        self.last_switch_at = now

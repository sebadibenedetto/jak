"""Value Object TemperatureRange: temperatura objetivo + banda muerta (deadband)."""
from __future__ import annotations

from dataclasses import dataclass

from domain.exceptions import InvalidValueError


@dataclass(frozen=True)
class TemperatureRange:
    target_celsius: float
    deadband_celsius: float

    def __post_init__(self) -> None:
        if not 10.0 <= self.target_celsius <= 32.0:
            raise InvalidValueError("La temperatura objetivo debe estar entre 10 y 32 °C")
        if not 0.2 <= self.deadband_celsius <= 5.0:
            raise InvalidValueError("La banda muerta debe estar entre 0,2 y 5 °C")

    @property
    def lower_celsius(self) -> float:
        return self.target_celsius - self.deadband_celsius

    @property
    def upper_celsius(self) -> float:
        return self.target_celsius + self.deadband_celsius

    def is_above(self, temperature_celsius: float) -> bool:
        return temperature_celsius >= self.upper_celsius

    def is_below(self, temperature_celsius: float) -> bool:
        return temperature_celsius <= self.lower_celsius

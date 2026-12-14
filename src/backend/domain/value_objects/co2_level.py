"""Value Object CO2Level: una concentración de CO2 válida y su clasificación."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from domain.exceptions import InvalidValueError

SCD40_MAX_PPM = 40_000  # rango de salida del sensor según la hoja de datos


class AirQuality(str, Enum):
    GOOD = "good"
    WARNING = "warning"
    CRITICAL = "critical"

    @property
    def severity(self) -> int:
        return {AirQuality.GOOD: 0, AirQuality.WARNING: 1, AirQuality.CRITICAL: 2}[self]


@dataclass(frozen=True)
class CO2Level:
    ppm: int

    def __post_init__(self) -> None:
        if not isinstance(self.ppm, int) or not 0 <= self.ppm <= SCD40_MAX_PPM:
            raise InvalidValueError(f"CO2 fuera de rango: {self.ppm!r} ppm")

    def classify(self, warning_ppm: int, critical_ppm: int) -> AirQuality:
        if self.ppm >= critical_ppm:
            return AirQuality.CRITICAL
        if self.ppm >= warning_ppm:
            return AirQuality.WARNING
        return AirQuality.GOOD

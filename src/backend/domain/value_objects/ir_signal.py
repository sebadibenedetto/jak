"""Value Object IRSignal: una trama infrarroja cruda (marcas y espacios en µs)."""
from __future__ import annotations

from dataclasses import dataclass

from domain.exceptions import InvalidValueError

MIN_PULSES = 3
MAX_PULSES = 1000          # el firmware de Mega admite 749; dejamos margen al futuro
MAX_PULSE_MICROS = 65_000  # el firmware satura en 12 750 µs igualmente


@dataclass(frozen=True)
class IRSignal:
    frequency_khz: int
    pulses: tuple[int, ...]

    def __post_init__(self) -> None:
        if not 30 <= self.frequency_khz <= 60:
            raise InvalidValueError(f"Frecuencia IR inválida: {self.frequency_khz} kHz")
        if not MIN_PULSES <= len(self.pulses) <= MAX_PULSES:
            raise InvalidValueError(f"La trama debe tener entre {MIN_PULSES} y {MAX_PULSES} pulsos")
        if any((not isinstance(pulse, int)) or not 1 <= pulse <= MAX_PULSE_MICROS for pulse in self.pulses):
            raise InvalidValueError("Cada pulso debe ser un entero entre 1 y 65000 µs")

    @classmethod
    def from_list(cls, frequency_khz: int, pulses: list[int]) -> "IRSignal":
        return cls(frequency_khz=frequency_khz, pulses=tuple(pulses))

    @property
    def pulse_count(self) -> int:
        return len(self.pulses)

    @property
    def duration_ms(self) -> float:
        return sum(self.pulses) / 1000

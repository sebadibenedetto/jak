"""Entidades de alertas de CO2: la regla (configuración) y su estado (memoria).

Separar regla y estado permite cambiar umbrales desde la web sin "olvidar"
si ya avisamos hace 5 minutos.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from domain.exceptions import InvalidValueError
from domain.value_objects.co2_level import AirQuality


@dataclass(frozen=True)
class AlertRule:
    enabled: bool = True
    warning_ppm: int = 1000
    critical_ppm: int = 1400
    reset_ppm: int = 850        # histéresis: recién por debajo de esto "se rearma"
    cooldown_minutes: int = 30  # tiempo mínimo entre avisos (recordatorios)
    notify_recovery: bool = True

    def __post_init__(self) -> None:
        if not 400 <= self.reset_ppm < self.warning_ppm < self.critical_ppm <= 5000:
            raise InvalidValueError("Debe cumplirse 400 ≤ rearme < advertencia < crítico ≤ 5000 ppm")
        if not 1 <= self.cooldown_minutes <= 1440:
            raise InvalidValueError("El cooldown debe estar entre 1 y 1440 minutos")


@dataclass
class AlertState:
    level: AirQuality = AirQuality.GOOD
    last_notified_at: datetime | None = None
    last_notified_level: AirQuality | None = None

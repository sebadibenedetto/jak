"""Entidad SensorReading: una medición de un ambiente en un instante."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from domain.value_objects.co2_level import CO2Level

MAIN_SOURCE = "main"  # el SCD40 conectado al Arduino principal


@dataclass(frozen=True)
class SensorReading:
    source: str                  # "main" o el nombre del nodo LoRa ("dormitorio")
    timestamp: datetime
    temperature_celsius: float
    humidity_percent: float | None = None
    co2: CO2Level | None = None  # solo el SCD40 mide CO2
    rssi_dbm: int | None = None  # solo los nodos LoRa

    @property
    def is_main(self) -> bool:
        return self.source == MAIN_SOURCE

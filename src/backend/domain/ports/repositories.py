"""Puertos de persistencia (IRepository): el dominio pide, la infraestructura decide cómo guardar."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from domain.entities.alert_rule import AlertRule, AlertState
from domain.entities.appliance import Appliance
from domain.entities.climate_rule import ClimateRule
from domain.entities.remote_command import RemoteCommand
from domain.entities.sensor_reading import SensorReading


@dataclass(frozen=True)
class HistoryPoint:
    """Promedio de un intervalo (bucket) del historial."""

    timestamp: datetime
    co2: float | None
    temperature_celsius: float | None
    humidity_percent: float | None


class IReadingRepository(ABC):
    @abstractmethod
    def add(self, reading: SensorReading) -> None:
        raise NotImplementedError

    @abstractmethod
    def latest_by_source(self) -> list[SensorReading]:
        raise NotImplementedError

    @abstractmethod
    def history(self, source: str, since: datetime, bucket_seconds: int) -> list[HistoryPoint]:
        raise NotImplementedError

    @abstractmethod
    def purge_older_than(self, cutoff: datetime) -> int:
        raise NotImplementedError


class IApplianceRepository(ABC):
    @abstractmethod
    def list(self) -> list[Appliance]:
        raise NotImplementedError

    @abstractmethod
    def get(self, appliance_id: int) -> Appliance | None:
        raise NotImplementedError

    @abstractmethod
    def save(self, appliance: Appliance) -> Appliance:
        """Inserta (id None) o actualiza. Devuelve la entidad con id."""

    @abstractmethod
    def delete(self, appliance_id: int) -> bool:
        raise NotImplementedError


class ICommandRepository(ABC):
    @abstractmethod
    def list(self, appliance_id: int | None = None) -> list[RemoteCommand]:
        raise NotImplementedError

    @abstractmethod
    def get(self, command_id: int) -> RemoteCommand | None:
        raise NotImplementedError

    @abstractmethod
    def find_by_name(self, appliance_id: int, name: str) -> RemoteCommand | None:
        raise NotImplementedError

    @abstractmethod
    def save(self, command: RemoteCommand) -> RemoteCommand:
        raise NotImplementedError

    @abstractmethod
    def delete(self, command_id: int) -> bool:
        raise NotImplementedError


class IClimateRuleRepository(ABC):
    @abstractmethod
    def list(self) -> list[ClimateRule]:
        raise NotImplementedError

    @abstractmethod
    def get(self, rule_id: int) -> ClimateRule | None:
        raise NotImplementedError

    @abstractmethod
    def save(self, rule: ClimateRule) -> ClimateRule:
        raise NotImplementedError

    @abstractmethod
    def delete(self, rule_id: int) -> bool:
        raise NotImplementedError


class ISettingsRepository(ABC):
    @abstractmethod
    def get_alert_rule(self) -> AlertRule:
        raise NotImplementedError

    @abstractmethod
    def save_alert_rule(self, rule: AlertRule) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_alert_state(self) -> AlertState:
        raise NotImplementedError

    @abstractmethod
    def save_alert_state(self, state: AlertState) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_telegram_chat_ids(self) -> list[str]:
        raise NotImplementedError

    @abstractmethod
    def save_telegram_chat_ids(self, chat_ids: list[str]) -> None:
        raise NotImplementedError

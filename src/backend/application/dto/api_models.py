"""DTOs de la API REST/WebSocket: lo que viaja entre backend y frontend.

Se usan nombres snake_case idénticos a los del contrato serie (co2, temp, hum)
para que el frontend (frontend/src/domain/models.ts) los replique 1:1.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from domain.entities import Appliance, ClimateRule, RemoteCommand, SensorReading
from domain.entities.alert_rule import AlertRule
from domain.ports.repositories import HistoryPoint

AirQualityLevel = Literal["good", "warning", "critical"]


class ReadingDTO(BaseModel):
    source: str
    timestamp: datetime
    co2: int | None
    temp: float
    hum: float | None
    rssi: int | None
    air_quality: AirQualityLevel | None = None

    @classmethod
    def from_entity(cls, reading: SensorReading, air_quality: str | None = None) -> "ReadingDTO":
        return cls(
            source=reading.source,
            timestamp=reading.timestamp,
            co2=reading.co2.ppm if reading.co2 else None,
            temp=reading.temperature_celsius,
            hum=reading.humidity_percent,
            rssi=reading.rssi_dbm,
            air_quality=air_quality,  # type: ignore[arg-type]
        )


class HistoryPointDTO(BaseModel):
    timestamp: datetime
    co2: float | None
    temp: float | None
    hum: float | None

    @classmethod
    def from_point(cls, point: HistoryPoint) -> "HistoryPointDTO":
        return cls(
            timestamp=point.timestamp,
            co2=point.co2,
            temp=point.temperature_celsius,
            hum=point.humidity_percent,
        )


class DeviceStatusDTO(BaseModel):
    connected: bool
    fw: str | None = None
    board: str | None = None
    ir: str | None = None
    port: str | None = None


class ApplianceIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    room: str = Field(min_length=1, max_length=40)


class CommandDTO(BaseModel):
    id: int
    appliance_id: int
    name: str
    protocol: str
    code: list[int]
    hex: str
    created_at: datetime

    @classmethod
    def from_entity(cls, command: RemoteCommand) -> "CommandDTO":
        assert command.id is not None
        return cls(
            id=command.id,
            appliance_id=command.appliance_id,
            name=command.name,
            protocol=command.signal.protocol,
            code=list(command.signal.code),
            hex=command.signal.hex,
            created_at=command.created_at,
        )


class ApplianceDTO(BaseModel):
    id: int
    name: str
    room: str
    last_command_name: str | None
    last_command_at: datetime | None
    commands: list[CommandDTO] = []

    @classmethod
    def from_entity(cls, appliance: Appliance, commands: list[RemoteCommand]) -> "ApplianceDTO":
        assert appliance.id is not None
        return cls(
            id=appliance.id,
            name=appliance.name,
            room=appliance.room,
            last_command_name=appliance.last_command_name,
            last_command_at=appliance.last_command_at,
            commands=[CommandDTO.from_entity(command) for command in commands],
        )


class CapturedSignalDTO(BaseModel):
    capture_id: str
    protocol: str
    code: list[int]   # [addr_hi, addr_lo, cmd]
    hex: str          # "00 FF 45"


class TestCaptureIn(BaseModel):
    capture_id: str


class SaveCommandIn(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    capture_id: str
    replace_existing: bool = False


class AlertRuleDTO(BaseModel):
    enabled: bool
    warning_ppm: int = Field(ge=400, le=5000)
    critical_ppm: int = Field(ge=400, le=5000)
    reset_ppm: int = Field(ge=400, le=5000)
    cooldown_minutes: int = Field(ge=1, le=1440)
    notify_recovery: bool

    @classmethod
    def from_entity(cls, rule: AlertRule) -> "AlertRuleDTO":
        return cls(**rule.__dict__)

    def to_entity(self) -> AlertRule:
        return AlertRule(**self.model_dump())


class TelegramSettingsDTO(BaseModel):
    chat_ids: list[str] = Field(default_factory=list, max_length=10)
    bot_configured: bool = False


class ClimateRuleIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    mode: Literal["cool", "heat"]
    enabled: bool
    sensor_source: str = "main"
    target_celsius: float = Field(ge=10, le=32)
    deadband_celsius: float = Field(ge=0.2, le=5)
    on_command_id: int
    off_command_id: int
    min_cycle_minutes: int = Field(ge=3, le=120)


class ClimateRuleDTO(ClimateRuleIn):
    id: int
    is_on: bool
    last_switch_at: datetime | None

    @classmethod
    def from_entity(cls, rule: ClimateRule) -> "ClimateRuleDTO":
        assert rule.id is not None
        return cls(
            id=rule.id,
            name=rule.name,
            mode=rule.mode.value,
            enabled=rule.enabled,
            sensor_source=rule.sensor_source,
            target_celsius=rule.temperature.target_celsius,
            deadband_celsius=rule.temperature.deadband_celsius,
            on_command_id=rule.on_command_id,
            off_command_id=rule.off_command_id,
            min_cycle_minutes=rule.min_cycle_minutes,
            is_on=rule.is_on,
            last_switch_at=rule.last_switch_at,
        )


class UserDTO(BaseModel):
    email: str
    name: str
    picture: str | None = None


class GoogleLoginIn(BaseModel):
    credential: str = Field(min_length=10)


class AuthConfigDTO(BaseModel):
    google_client_id: str
    dev_login_enabled: bool

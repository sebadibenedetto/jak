"""Dobles de prueba (mocks/fakes) de los puertos: SIN Arduino, SIN SQLite, SIN Telegram."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from domain.entities import AlertRule, AlertState, Appliance, ClimateRule, RemoteCommand
from domain.exceptions import HardwareError
from domain.ports import (
    IApplianceRepository,
    IClimateRuleRepository,
    IClock,
    ICommandRepository,
    IEventPublisher,
    INotifier,
    ISerialGateway,
    ISettingsRepository,
    StatusHandler,
    TelemetryHandler,
)
from domain.value_objects import IRSignal


class FakeClock(IClock):
    def __init__(self, start: datetime | None = None) -> None:
        self.current = start or datetime(2026, 1, 15, 20, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self.current

    def advance(self, minutes: float) -> None:
        self.current += timedelta(minutes=minutes)


class RecordingNotifier(INotifier):
    def __init__(self) -> None:
        self.messages: list[str] = []

    async def notify(self, message: str) -> None:
        self.messages.append(message)


class RecordingEvents(IEventPublisher):
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    async def publish(self, event: dict[str, Any]) -> None:
        self.events.append(event)


class InMemorySettings(ISettingsRepository):
    def __init__(self, rule: AlertRule | None = None) -> None:
        self.rule = rule or AlertRule()
        self.state = AlertState()
        self.chat_ids: list[str] = []

    def get_alert_rule(self) -> AlertRule:
        return self.rule

    def save_alert_rule(self, rule: AlertRule) -> None:
        self.rule = rule

    def get_alert_state(self) -> AlertState:
        return AlertState(self.state.level, self.state.last_notified_at, self.state.last_notified_level)

    def save_alert_state(self, state: AlertState) -> None:
        self.state = state

    def get_telegram_chat_ids(self) -> list[str]:
        return self.chat_ids

    def save_telegram_chat_ids(self, chat_ids: list[str]) -> None:
        self.chat_ids = chat_ids


class InMemoryAppliances(IApplianceRepository):
    def __init__(self, *appliances: Appliance) -> None:
        self.items = {appliance.id: appliance for appliance in appliances if appliance.id is not None}

    def list(self) -> list[Appliance]:
        return list(self.items.values())

    def get(self, appliance_id: int) -> Appliance | None:
        return self.items.get(appliance_id)

    def save(self, appliance: Appliance) -> Appliance:
        if appliance.id is None:
            appliance.id = max(self.items, default=0) + 1
        self.items[appliance.id] = appliance
        return appliance

    def delete(self, appliance_id: int) -> bool:
        return self.items.pop(appliance_id, None) is not None


class InMemoryCommands(ICommandRepository):
    def __init__(self, *commands: RemoteCommand) -> None:
        self.items = {command.id: command for command in commands if command.id is not None}

    def list(self, appliance_id: int | None = None) -> list[RemoteCommand]:
        return [command for command in self.items.values() if appliance_id in (None, command.appliance_id)]

    def get(self, command_id: int) -> RemoteCommand | None:
        return self.items.get(command_id)

    def find_by_name(self, appliance_id: int, name: str) -> RemoteCommand | None:
        for command in self.items.values():
            if command.appliance_id == appliance_id and command.name.lower() == name.lower():
                return command
        return None

    def save(self, command: RemoteCommand) -> RemoteCommand:
        if command.id is None:
            command.id = max(self.items, default=0) + 1
        self.items[command.id] = command
        return command

    def delete(self, command_id: int) -> bool:
        return self.items.pop(command_id, None) is not None


class InMemoryClimateRules(IClimateRuleRepository):
    def __init__(self, *rules: ClimateRule) -> None:
        self.items = {rule.id: rule for rule in rules if rule.id is not None}

    def list(self) -> list[ClimateRule]:
        return list(self.items.values())

    def get(self, rule_id: int) -> ClimateRule | None:
        return self.items.get(rule_id)

    def save(self, rule: ClimateRule) -> ClimateRule:
        if rule.id is None:
            rule.id = max(self.items, default=0) + 1
        self.items[rule.id] = rule
        return rule

    def delete(self, rule_id: int) -> bool:
        return self.items.pop(rule_id, None) is not None


class FakeGateway(ISerialGateway):
    """Arduino de mentira: registra lo que se emite y puede simular fallas."""

    def __init__(self) -> None:
        self.sent: list[IRSignal] = []
        self.fail_with: HardwareError | None = None
        self.next_capture: IRSignal = IRSignal.from_list(38, [9000, 4500, 560, 560, 560])

    @property
    def is_connected(self) -> bool:
        return True

    @property
    def device_info(self) -> dict[str, Any]:
        return {"connected": True, "fw": "test", "board": "fake", "max_pulses": 199, "port": None}

    def set_handlers(self, on_telemetry: TelemetryHandler, on_status: StatusHandler) -> None:
        self.on_telemetry = on_telemetry

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None

    async def learn_ir(self) -> tuple[IRSignal, str]:
        if self.fail_with:
            raise self.fail_with
        return self.next_capture, "NEC"

    async def cancel_learning(self) -> None:
        return None

    async def send_ir(self, signal: IRSignal) -> None:
        if self.fail_with:
            raise self.fail_with
        self.sent.append(signal)

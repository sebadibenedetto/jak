"""Tests de EvaluateClimateAutomation: banda muerta + anti-short-cycling, sin Arduino."""
from __future__ import annotations

from datetime import UTC, datetime

import pytest

from application.use_cases import EvaluateClimateAutomation, SendIRCommand
from domain.entities import Appliance, ClimateAction, ClimateMode, ClimateRule, RemoteCommand, SensorReading
from domain.exceptions import HardwareError
from domain.value_objects import IRSignal, TemperatureRange
from tests.fakes import (
    FakeClock,
    FakeGateway,
    InMemoryAppliances,
    InMemoryClimateRules,
    InMemoryCommands,
    RecordingEvents,
    RecordingNotifier,
)

ON_SIGNAL = IRSignal.from_list(38, [3000, 3000, 500, 1500, 500])
OFF_SIGNAL = IRSignal.from_list(38, [3000, 3000, 500, 500, 500])


@pytest.fixture
def world():
    clock = FakeClock()
    created = datetime(2026, 1, 1, tzinfo=UTC)
    appliances = InMemoryAppliances(Appliance(id=1, name="Aire Living", room="Living"))
    commands = InMemoryCommands(
        RemoteCommand(id=10, appliance_id=1, name="Frío 24°", signal=ON_SIGNAL, created_at=created),
        RemoteCommand(id=11, appliance_id=1, name="Apagar", signal=OFF_SIGNAL, created_at=created),
    )
    rule = ClimateRule(
        id=1,
        name="Verano living",
        mode=ClimateMode.COOL,
        enabled=True,
        sensor_source="main",
        temperature=TemperatureRange(target_celsius=24.0, deadband_celsius=1.0),  # banda 23–25 °C
        on_command_id=10,
        off_command_id=11,
        min_cycle_minutes=10,
    )
    rules = InMemoryClimateRules(rule)
    gateway = FakeGateway()
    notifier = RecordingNotifier()
    send = SendIRCommand(gateway, appliances, commands, RecordingEvents(), clock)
    use_case = EvaluateClimateAutomation(rules, send, notifier, clock)
    return use_case, gateway, clock, rule, appliances


def reading(temperature: float, clock: FakeClock, source: str = "main") -> SensorReading:
    return SensorReading(source=source, timestamp=clock.now(), temperature_celsius=temperature)


async def test_deadband_and_anti_short_cycling(world) -> None:
    use_case, gateway, clock, rule, appliances = world

    await use_case.execute(reading(24.6, clock))         # dentro de la banda: nada
    assert gateway.sent == []

    decisions = await use_case.execute(reading(25.2, clock))  # ≥ 25 → encender
    assert [d.action for d in decisions] == [ClimateAction.TURN_ON]
    assert gateway.sent == [ON_SIGNAL]
    assert rule.is_on
    assert appliances.get(1).last_command_name == "Frío 24°"

    clock.advance(minutes=4)
    await use_case.execute(reading(22.5, clock))         # ya enfrió, pero solo pasaron 4 min: protegemos el compresor
    assert len(gateway.sent) == 1

    clock.advance(minutes=7)                              # 11 min desde el encendido
    decisions = await use_case.execute(reading(22.8, clock))
    assert [d.action for d in decisions] == [ClimateAction.TURN_OFF]
    assert gateway.sent == [ON_SIGNAL, OFF_SIGNAL]
    assert not rule.is_on

    clock.advance(minutes=1)
    await use_case.execute(reading(25.5, clock))         # vuelve el calor enseguida: esperar 10 min otra vez
    assert len(gateway.sent) == 2


async def test_hardware_failure_does_not_change_state(world) -> None:
    use_case, gateway, clock, rule, _ = world
    gateway.fail_with = HardwareError("disconnected", "USB desenchufado")

    decisions = await use_case.execute(reading(26.0, clock))

    assert decisions[0].executed is False
    assert rule.is_on is False             # no "creemos" que el aire está prendido
    assert rule.last_switch_at is None     # y se reintenta con la próxima lectura

    gateway.fail_with = None
    decisions = await use_case.execute(reading(26.0, clock))
    assert decisions[0].executed is True


async def test_rule_only_listens_to_its_sensor(world) -> None:
    use_case, gateway, clock, _, _ = world
    await use_case.execute(reading(30.0, clock, source="dormitorio"))
    assert gateway.sent == []


async def test_heat_mode_turns_on_when_cold(world) -> None:
    use_case, gateway, clock, rule, _ = world
    rule.mode = ClimateMode.HEAT
    rule.temperature = TemperatureRange(21.0, 1.0)  # banda 20–22 °C
    await use_case.execute(reading(19.8, clock))
    assert gateway.sent == [ON_SIGNAL]

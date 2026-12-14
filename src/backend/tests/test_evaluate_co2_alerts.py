"""Tests del caso de uso EvaluateCO2Alerts: histéresis + cooldown, sin hardware."""
from __future__ import annotations

import pytest

from application.use_cases import EvaluateCO2Alerts
from domain.entities import AlertRule
from domain.value_objects import AirQuality, CO2Level
from tests.fakes import FakeClock, InMemorySettings, RecordingEvents, RecordingNotifier


@pytest.fixture
def setup() -> tuple[EvaluateCO2Alerts, RecordingNotifier, FakeClock, InMemorySettings, RecordingEvents]:
    settings = InMemorySettings(AlertRule(warning_ppm=1000, critical_ppm=1400, reset_ppm=850, cooldown_minutes=30))
    notifier = RecordingNotifier()
    events = RecordingEvents()
    clock = FakeClock()
    return EvaluateCO2Alerts(settings, notifier, events, clock), notifier, clock, settings, events


async def test_oscillating_around_threshold_notifies_only_once(setup) -> None:
    """El caso del spec: 999 ↔ 1001 ppm NO debe bombardear el celular."""
    use_case, notifier, clock, settings, _ = setup

    for ppm in [990, 1001, 999, 1001, 998, 1002, 999, 1001]:
        await use_case.execute(CO2Level(ppm))
        clock.advance(minutes=1)

    assert len(notifier.messages) == 1
    assert "1001 ppm" in notifier.messages[0]
    assert settings.state.level is AirQuality.WARNING  # 999 está en la zona de histéresis


async def test_escalation_reminder_and_recovery(setup) -> None:
    use_case, notifier, clock, settings, events = setup

    await use_case.execute(CO2Level(1050))           # → advertencia (aviso 1)
    clock.advance(minutes=2)
    await use_case.execute(CO2Level(1450))           # → crítico: es más grave, avisa aunque no pasó el cooldown (2)
    clock.advance(minutes=10)
    await use_case.execute(CO2Level(1300))           # bajó de 1400 pero no de 1000: sigue crítico (histéresis)
    assert settings.state.level is AirQuality.CRITICAL  # sigue crítico: aún no bajó de 1000
    clock.advance(minutes=25)
    await use_case.execute(CO2Level(1420))           # pasaron 35 min desde el último aviso → recordatorio (3)
    clock.advance(minutes=5)
    await use_case.execute(CO2Level(900))            # baja a advertencia (900 < 1000) sin avisar
    assert settings.state.level is AirQuality.WARNING
    clock.advance(minutes=5)
    await use_case.execute(CO2Level(840))            # < 850: rearme + aviso de recuperación (4)

    assert len(notifier.messages) == 4
    assert notifier.messages[0].startswith("🟡")
    assert notifier.messages[1].startswith("🔴")
    assert notifier.messages[2].startswith("⏰")
    assert notifier.messages[3].startswith("🟢")
    assert settings.state.level is AirQuality.GOOD
    assert [event["level"] for event in events.events] == ["warning", "critical", "warning", "good"]

    clock.advance(minutes=1)
    await use_case.execute(CO2Level(1010))           # ciclo nuevo: se rearmó, vuelve a avisar
    assert len(notifier.messages) == 5


async def test_disabled_rule_never_notifies(setup) -> None:
    use_case, notifier, _, settings, _ = setup
    settings.rule = AlertRule(enabled=False)
    await use_case.execute(CO2Level(3000))
    assert notifier.messages == []

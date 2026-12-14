"""Caso de uso EvaluateClimateAutomation: aplica reglas Verano/Invierno con anti-short-cycling.

La decisión (banda muerta + tiempo mínimo entre ciclos) vive en la entidad
ClimateRule. Este caso de uso orquesta: busca reglas, dispara el IR y persiste.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

from application.use_cases.send_ir_command import SendIRCommand
from domain.entities import ClimateAction, SensorReading
from domain.exceptions import DomainError
from domain.ports import IClimateRuleRepository, IClock, INotifier

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AutomationDecision:
    rule_id: int
    action: ClimateAction
    executed: bool
    error: str | None = None


class EvaluateClimateAutomation:
    def __init__(
        self,
        rules: IClimateRuleRepository,
        send_command: SendIRCommand,
        notifier: INotifier,
        clock: IClock,
    ) -> None:
        self._rules = rules
        self._send_command = send_command
        self._notifier = notifier
        self._clock = clock

    async def execute(self, reading: SensorReading) -> list[AutomationDecision]:
        decisions: list[AutomationDecision] = []
        now = self._clock.now()

        for rule in self._rules.list():
            if rule.sensor_source != reading.source:
                continue
            action = rule.decide(reading.temperature_celsius, now)
            if action is None:
                continue
            assert rule.id is not None

            command_id = rule.on_command_id if action is ClimateAction.TURN_ON else rule.off_command_id
            try:
                await self._send_command.execute(command_id, origin="automation")
            except DomainError as exc:
                # No marcamos el cambio: se reintentará con la próxima lectura.
                logger.warning("Regla %s no pudo ejecutar %s: %s", rule.name, action.value, exc)
                decisions.append(AutomationDecision(rule.id, action, executed=False, error=str(exc)))
                continue

            rule.apply(action, now)
            self._rules.save(rule)
            decisions.append(AutomationDecision(rule.id, action, executed=True))

            verb = "encendí" if action is ClimateAction.TURN_ON else "apagué"
            await self._safe_notify(
                f"🤖 {rule.name}: {verb} el equipo ({reading.temperature_celsius:.1f} °C, "
                f"objetivo {rule.temperature.target_celsius:.1f} °C)."
            )
        return decisions

    async def _safe_notify(self, message: str) -> None:
        try:
            await self._notifier.notify(message)
        except Exception:  # noqa: BLE001
            logger.exception("No se pudo notificar la automatización")

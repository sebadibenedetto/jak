"""Caso de uso EvaluateCO2Alerts: máquina de estados con histéresis y cooldown.

Reglas (con los valores por defecto 1000 / 1400 / 850 ppm y 30 min):
  * Subir de nivel (BUENO→ADVERTENCIA→CRÍTICO) cambia el estado al instante.
    Se avisa si el nivel es más grave que el último avisado o si ya pasó el cooldown.
  * Bajar de CRÍTICO a ADVERTENCIA exige caer por debajo del umbral de advertencia
    (no alcanza con 1399 ppm): evita el "ping-pong" en el límite.
  * Volver a BUENO exige caer por debajo de reset_ppm (850). Entre 850 y 1000 se
    mantiene el estado anterior: esa franja es la histéresis.
  * Mientras el aire siga mal, se manda un recordatorio cada `cooldown_minutes`.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

from domain.entities.alert_rule import AlertRule, AlertState
from domain.ports import IClock, IEventPublisher, INotifier, ISettingsRepository
from domain.value_objects.co2_level import AirQuality, CO2Level

logger = logging.getLogger(__name__)

MESSAGES = {
    AirQuality.WARNING: "🟡 CO₂ en {ppm} ppm: conviene ventilar 5 minutos.",
    AirQuality.CRITICAL: "🔴 CO₂ en {ppm} ppm: ¡ventilá ya! El aire está muy cargado.",
}
REMINDER_PREFIX = "⏰ Recordatorio: "
RECOVERY_MESSAGE = "🟢 Aire recuperado: CO₂ en {ppm} ppm."


@dataclass(frozen=True)
class AlertOutcome:
    previous_level: AirQuality
    level: AirQuality
    notified: bool
    message: str | None = None


class EvaluateCO2Alerts:
    def __init__(
        self,
        settings: ISettingsRepository,
        notifier: INotifier,
        events: IEventPublisher,
        clock: IClock,
    ) -> None:
        self._settings = settings
        self._notifier = notifier
        self._events = events
        self._clock = clock

    async def execute(self, co2: CO2Level) -> AlertOutcome:
        rule = self._settings.get_alert_rule()
        state = self._settings.get_alert_state()
        previous_level = state.level

        if not rule.enabled:
            return AlertOutcome(previous_level, previous_level, notified=False)

        new_level = self._next_level(rule, state.level, co2)
        message = self._message_for(rule, state, previous_level, new_level, co2)

        state.level = new_level
        notified = False
        if message is not None:
            notified = await self._send(message)
            state.last_notified_at = self._clock.now()
            state.last_notified_level = None if new_level is AirQuality.GOOD else new_level
        self._settings.save_alert_state(state)

        if new_level is not previous_level:
            await self._events.publish(
                {"type": "alert", "level": new_level.value, "previous": previous_level.value, "co2": co2.ppm}
            )
        return AlertOutcome(previous_level, new_level, notified, message)

    # ------------------------------------------------------------------ lógica
    @staticmethod
    def _next_level(rule: AlertRule, current: AirQuality, co2: CO2Level) -> AirQuality:
        measured = co2.classify(rule.warning_ppm, rule.critical_ppm)
        if measured.severity > current.severity:
            return measured  # subir es inmediato
        if co2.ppm < rule.reset_ppm:
            return AirQuality.GOOD  # recién acá se "rearma" la alerta
        if current is AirQuality.CRITICAL and co2.ppm < rule.warning_ppm:
            return AirQuality.WARNING
        return current  # zona de histéresis: mantenemos el estado

    def _message_for(
        self,
        rule: AlertRule,
        state: AlertState,
        previous: AirQuality,
        new: AirQuality,
        co2: CO2Level,
    ) -> str | None:
        if new is AirQuality.GOOD:
            if previous is not AirQuality.GOOD and rule.notify_recovery and state.last_notified_level:
                return RECOVERY_MESSAGE.format(ppm=co2.ppm)
            return None

        cooldown_elapsed = self._cooldown_elapsed(rule, state)
        last_severity = state.last_notified_level.severity if state.last_notified_level else -1

        if new.severity > last_severity:
            return MESSAGES[new].format(ppm=co2.ppm)  # novedad: más grave que lo ya avisado
        if cooldown_elapsed:
            return REMINDER_PREFIX + MESSAGES[new].format(ppm=co2.ppm)
        return None

    def _cooldown_elapsed(self, rule: AlertRule, state: AlertState) -> bool:
        if state.last_notified_at is None:
            return True
        elapsed_minutes = (self._clock.now() - state.last_notified_at).total_seconds() / 60
        return elapsed_minutes >= rule.cooldown_minutes

    async def _send(self, message: str) -> bool:
        try:
            await self._notifier.notify(message)
            return True
        except Exception:  # noqa: BLE001 — una caída de Telegram no debe frenar la telemetría
            logger.exception("No se pudo enviar la notificación")
            return False

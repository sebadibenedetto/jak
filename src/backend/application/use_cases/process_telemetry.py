"""Caso de uso ProcessTelemetry: valida, guarda, difunde y dispara las evaluaciones."""
from __future__ import annotations

import logging
from typing import Any

from application.dto.api_models import ReadingDTO
from application.dto.serial_messages import TelemetryMessage
from application.use_cases.evaluate_climate_automation import EvaluateClimateAutomation
from application.use_cases.evaluate_co2_alerts import EvaluateCO2Alerts
from domain.entities import MAIN_SOURCE, SensorReading
from domain.exceptions import InvalidValueError
from domain.ports import IClock, IEventPublisher, IReadingRepository, ISettingsRepository
from domain.value_objects import CO2Level

logger = logging.getLogger(__name__)


class ProcessTelemetry:
    def __init__(
        self,
        readings: IReadingRepository,
        settings: ISettingsRepository,
        evaluate_alerts: EvaluateCO2Alerts,
        evaluate_climate: EvaluateClimateAutomation,
        events: IEventPublisher,
        clock: IClock,
    ) -> None:
        self._readings = readings
        self._settings = settings
        self._evaluate_alerts = evaluate_alerts
        self._evaluate_climate = evaluate_climate
        self._events = events
        self._clock = clock

    async def execute(self, raw_message: dict[str, Any]) -> SensorReading | None:
        try:
            message = TelemetryMessage.model_validate(raw_message)
            co2 = CO2Level(message.co2) if message.co2 is not None else None
        except (ValueError, InvalidValueError) as exc:
            logger.warning("Telemetría descartada %s: %s", raw_message, exc)
            return None

        reading = SensorReading(
            source=message.node or MAIN_SOURCE,
            timestamp=self._clock.now(),
            temperature_celsius=message.temp,
            humidity_percent=message.hum,
            co2=co2,
            rssi_dbm=message.rssi,
        )
        self._readings.add(reading)

        air_quality = None
        if reading.co2 is not None:
            rule = self._settings.get_alert_rule()
            air_quality = reading.co2.classify(rule.warning_ppm, rule.critical_ppm).value
        await self._events.publish(
            {"type": "telemetry", **ReadingDTO.from_entity(reading, air_quality).model_dump(mode="json")}
        )

        if reading.co2 is not None:
            await self._evaluate_alerts.execute(reading.co2)
        await self._evaluate_climate.execute(reading)
        return reading

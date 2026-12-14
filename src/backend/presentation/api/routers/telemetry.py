"""Router de telemetría: última lectura por ambiente, historial y estado del Arduino."""
from __future__ import annotations

from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends

from application.dto.api_models import DeviceStatusDTO, HistoryPointDTO, ReadingDTO
from presentation.api.dependencies import ContainerDep, require_user

router = APIRouter(prefix="/api", tags=["telemetry"], dependencies=[Depends(require_user)])

# rango → (ventana, tamaño del bucket). 24 h en buckets de 10 min = 144 puntos;
# 7 días en buckets de 1 h = 168 puntos: livianos para un celular.
RANGES = {"24h": (timedelta(hours=24), 600), "7d": (timedelta(days=7), 3600)}


@router.get("/status", response_model=DeviceStatusDTO)
def device_status(container: ContainerDep) -> DeviceStatusDTO:
    return DeviceStatusDTO(**container.gateway.device_info)


@router.get("/readings/latest", response_model=list[ReadingDTO])
def latest_readings(container: ContainerDep) -> list[ReadingDTO]:
    rule = container.settings_repo.get_alert_rule()
    return [
        ReadingDTO.from_entity(
            reading,
            reading.co2.classify(rule.warning_ppm, rule.critical_ppm).value if reading.co2 else None,
        )
        for reading in container.readings.latest_by_source()
    ]


@router.get("/readings/history", response_model=list[HistoryPointDTO])
def readings_history(
    container: ContainerDep, source: str = "main", range: Literal["24h", "7d"] = "24h"  # noqa: A002
) -> list[HistoryPointDTO]:
    window, bucket_seconds = RANGES[range]
    since = container.clock.now() - window
    return [HistoryPointDTO.from_point(point) for point in container.readings.history(source, since, bucket_seconds)]

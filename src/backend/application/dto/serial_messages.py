"""DTOs del contrato NDJSON (Fase 2). Espejo 1:1 de lo que emite y recibe el firmware.

Si cambiás un nombre de campo acá, tenés que cambiarlo también en:
  - firmware/central_confort/central_confort.ino   (C++)
  - frontend/src/domain/models.ts                   (TypeScript)
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# ----------------------------------------------------------- Arduino → PC


class _Incoming(BaseModel):
    model_config = ConfigDict(extra="ignore")  # tolerante: campos nuevos no rompen


class HelloMessage(_Incoming):
    type: Literal["hello"]
    fw: str
    board: str
    max_pulses: int


class TelemetryMessage(_Incoming):
    type: Literal["telemetry"]
    co2: int | None = None       # ppm (solo SCD40 principal)
    temp: float                  # °C
    hum: float | None = None     # %HR
    node: str | None = None      # presente solo si viene de un nodo LoRa
    rssi: int | None = None      # dBm (solo LoRa)


class IrCapturedMessage(_Incoming):
    type: Literal["ir_captured"]
    protocol: Literal["RAW"]
    decoded: str = "UNKNOWN"     # protocolo reconocido por IRremote (informativo)
    id: int | None = None
    freq: int = 38               # kHz
    data: list[int] = Field(min_length=1)  # µs alternando marca/espacio


class AckMessage(_Incoming):
    type: Literal["ack"]
    cmd: str
    id: int | None = None


class ErrMessage(_Incoming):
    type: Literal["err"]
    cmd: str | None = None
    id: int | None = None
    code: str
    detail: str = ""


# ----------------------------------------------------------- PC → Arduino


class _Outgoing(BaseModel):
    def to_line(self) -> bytes:
        return (self.model_dump_json(exclude_none=True) + "\n").encode("ascii")


class PingCommand(_Outgoing):
    cmd: Literal["ping"] = "ping"
    id: int


class IrLearnStartCommand(_Outgoing):
    cmd: Literal["ir_learn_start"] = "ir_learn_start"
    id: int


class IrLearnCancelCommand(_Outgoing):
    cmd: Literal["ir_learn_cancel"] = "ir_learn_cancel"
    id: int


class IrSendCommand(_Outgoing):
    cmd: Literal["ir_send"] = "ir_send"
    id: int
    freq: int
    data: list[int]

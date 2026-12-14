"""Casos de uso del asistente de seteo IR: StartIRLearning, TestCapturedSignal, SaveLearnedCommand.

Flujo (wizard paso 3):
  1. StartIRLearning   → el Arduino escucha; al capturar, la señal queda en un
                         "borrador" en memoria con un capture_id.
  2. TestCapturedSignal → emite el borrador (sin guardarlo) para probar el equipo.
  3. SaveLearnedCommand → persiste el borrador como botón de un electrodoméstico.

Los borradores expiran a los 10 minutos: nunca se guarda en la base algo que no
se confirmó.
"""
from __future__ import annotations

import asyncio
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from domain.entities import RemoteCommand
from domain.exceptions import HardwareError, InvalidValueError, NotFoundError
from domain.ports import IApplianceRepository, IClock, ICommandRepository, IEventPublisher, ISerialGateway
from domain.value_objects import IRSignal

DRAFT_TTL = timedelta(minutes=10)


@dataclass(frozen=True)
class CapturedDraft:
    capture_id: str
    signal: IRSignal
    decoded: str
    captured_at: datetime


class CaptureDraftStore:
    """Memoria temporal de capturas pendientes de confirmar (compartida por los 3 casos de uso)."""

    def __init__(self, clock: IClock) -> None:
        self._clock = clock
        self._drafts: dict[str, CapturedDraft] = {}

    def put(self, signal: IRSignal, decoded: str) -> CapturedDraft:
        self._purge()
        draft = CapturedDraft(secrets.token_urlsafe(8), signal, decoded, self._clock.now())
        self._drafts[draft.capture_id] = draft
        return draft

    def get(self, capture_id: str) -> CapturedDraft:
        self._purge()
        draft = self._drafts.get(capture_id)
        if draft is None:
            raise NotFoundError("La captura expiró o no existe: volvé a escuchar")
        return draft

    def discard(self, capture_id: str) -> None:
        self._drafts.pop(capture_id, None)

    def _purge(self) -> None:
        limit = self._clock.now() - DRAFT_TTL
        for capture_id in [key for key, draft in self._drafts.items() if draft.captured_at < limit]:
            del self._drafts[capture_id]


class StartIRLearning:
    def __init__(self, gateway: ISerialGateway, drafts: CaptureDraftStore, events: IEventPublisher) -> None:
        self._gateway = gateway
        self._drafts = drafts
        self._events = events
        self._lock = asyncio.Lock()  # un solo aprendizaje a la vez en todo el hogar

    async def execute(self) -> CapturedDraft:
        if self._lock.locked():
            raise HardwareError("busy", "Ya hay una captura en curso")
        async with self._lock:
            await self._events.publish({"type": "ir_learning", "status": "listening"})
            try:
                signal, decoded = await self._gateway.learn_ir()
            except HardwareError as exc:
                await self._events.publish(
                    {"type": "ir_learning", "status": "failed", "code": exc.code, "detail": exc.detail}
                )
                raise
            draft = self._drafts.put(signal, decoded)
            await self._events.publish(
                {
                    "type": "ir_learning",
                    "status": "captured",
                    "capture_id": draft.capture_id,
                    "pulse_count": signal.pulse_count,
                }
            )
            return draft


class TestCapturedSignal:
    __test__ = False  # evita que pytest la confunda con una clase de tests

    def __init__(self, gateway: ISerialGateway, drafts: CaptureDraftStore) -> None:
        self._gateway = gateway
        self._drafts = drafts

    async def execute(self, capture_id: str) -> None:
        draft = self._drafts.get(capture_id)
        await self._gateway.send_ir(draft.signal)


class SaveLearnedCommand:
    def __init__(
        self,
        appliances: IApplianceRepository,
        commands: ICommandRepository,
        drafts: CaptureDraftStore,
        clock: IClock,
    ) -> None:
        self._appliances = appliances
        self._commands = commands
        self._drafts = drafts
        self._clock = clock

    def execute(self, appliance_id: int, name: str, capture_id: str, replace_existing: bool) -> RemoteCommand:
        if self._appliances.get(appliance_id) is None:
            raise NotFoundError(f"No existe el equipo {appliance_id}")
        draft = self._drafts.get(capture_id)

        existing = self._commands.find_by_name(appliance_id, name.strip())
        if existing is not None and not replace_existing:
            raise InvalidValueError(f"Ya existe un botón llamado '{name.strip()}' en este equipo")

        command = RemoteCommand(
            id=existing.id if existing else None,
            appliance_id=appliance_id,
            name=name,
            signal=draft.signal,
            created_at=self._clock.now(),
        )
        saved = self._commands.save(command)
        self._drafts.discard(capture_id)
        return saved

"""Router de electrodomésticos, botones (control remoto universal) y seteo IR (wizard)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from application.dto.api_models import (
    ApplianceDTO,
    ApplianceIn,
    CapturedSignalDTO,
    CommandDTO,
    SaveCommandIn,
    TestCaptureIn,
)
from domain.entities import Appliance
from presentation.api.dependencies import ContainerDep, require_user

router = APIRouter(prefix="/api", tags=["appliances"], dependencies=[Depends(require_user)])


def _appliance_dto(container: ContainerDep, appliance: Appliance) -> ApplianceDTO:
    assert appliance.id is not None
    return ApplianceDTO.from_entity(appliance, container.commands.list(appliance.id))


# ------------------------------------------------------------ electrodomésticos
@router.get("/appliances", response_model=list[ApplianceDTO])
def list_appliances(container: ContainerDep) -> list[ApplianceDTO]:
    return [_appliance_dto(container, appliance) for appliance in container.appliances.list()]


@router.post("/appliances", response_model=ApplianceDTO, status_code=status.HTTP_201_CREATED)
def create_appliance(body: ApplianceIn, container: ContainerDep) -> ApplianceDTO:
    appliance = container.appliances.save(Appliance(id=None, name=body.name, room=body.room))
    return _appliance_dto(container, appliance)


@router.put("/appliances/{appliance_id}", response_model=ApplianceDTO)
def update_appliance(appliance_id: int, body: ApplianceIn, container: ContainerDep) -> ApplianceDTO:
    appliance = container.appliances.get(appliance_id)
    if appliance is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Equipo inexistente")
    updated = Appliance(
        id=appliance.id,
        name=body.name,
        room=body.room,
        last_command_name=appliance.last_command_name,
        last_command_at=appliance.last_command_at,
    )
    return _appliance_dto(container, container.appliances.save(updated))


@router.delete("/appliances/{appliance_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_appliance(appliance_id: int, container: ContainerDep) -> None:
    if not container.appliances.delete(appliance_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Equipo inexistente")


# ------------------------------------------------------------ botones
@router.post("/commands/{command_id}/send", response_model=ApplianceDTO)
async def send_command(command_id: int, container: ContainerDep) -> ApplianceDTO:
    result = await container.send_command.execute(command_id)
    return _appliance_dto(container, result.appliance)


@router.delete("/commands/{command_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_command(command_id: int, container: ContainerDep) -> None:
    if not container.commands.delete(command_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Botón inexistente")


# ------------------------------------------------------------ seteo IR (wizard paso 3)
@router.post("/ir/learn", response_model=CapturedSignalDTO)
async def learn_signal(container: ContainerDep) -> CapturedSignalDTO:
    """Bloquea hasta capturar (≤ 20 s). El progreso también se difunde por WebSocket."""
    draft = await container.start_learning.execute()
    return CapturedSignalDTO(
        capture_id=draft.capture_id,
        freq=draft.signal.frequency_khz,
        pulse_count=draft.signal.pulse_count,
        duration_ms=round(draft.signal.duration_ms, 1),
        decoded=draft.decoded,
        data=list(draft.signal.pulses),
    )


@router.post("/ir/cancel", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_learning(container: ContainerDep) -> None:
    await container.gateway.cancel_learning()


@router.post("/ir/test", status_code=status.HTTP_204_NO_CONTENT)
async def test_signal(body: TestCaptureIn, container: ContainerDep) -> None:
    await container.test_capture.execute(body.capture_id)


@router.post(
    "/appliances/{appliance_id}/commands", response_model=CommandDTO, status_code=status.HTTP_201_CREATED
)
def save_learned_command(appliance_id: int, body: SaveCommandIn, container: ContainerDep) -> CommandDTO:
    command = container.save_learned.execute(appliance_id, body.name, body.capture_id, body.replace_existing)
    return CommandDTO.from_entity(command)

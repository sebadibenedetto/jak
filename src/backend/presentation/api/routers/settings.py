"""Router de configuración: alertas de CO2, Telegram y reglas de clima Verano/Invierno."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from application.dto.api_models import AlertRuleDTO, ClimateRuleDTO, ClimateRuleIn, TelegramSettingsDTO
from domain.entities import ClimateMode, ClimateRule
from domain.exceptions import InvalidValueError
from domain.value_objects import TemperatureRange
from presentation.api.dependencies import ContainerDep, require_user

router = APIRouter(prefix="/api/settings", tags=["settings"], dependencies=[Depends(require_user)])


# ------------------------------------------------------------ alertas de CO2
@router.get("/alerts", response_model=AlertRuleDTO)
def get_alert_rule(container: ContainerDep) -> AlertRuleDTO:
    return AlertRuleDTO.from_entity(container.settings_repo.get_alert_rule())


@router.put("/alerts", response_model=AlertRuleDTO)
def update_alert_rule(body: AlertRuleDTO, container: ContainerDep) -> AlertRuleDTO:
    rule = body.to_entity()  # valida rearme < advertencia < crítico (InvalidValueError → 422)
    container.settings_repo.save_alert_rule(rule)
    return AlertRuleDTO.from_entity(rule)


# ------------------------------------------------------------ Telegram
@router.get("/telegram", response_model=TelegramSettingsDTO)
def get_telegram(container: ContainerDep) -> TelegramSettingsDTO:
    return TelegramSettingsDTO(
        chat_ids=container.settings_repo.get_telegram_chat_ids(),
        bot_configured=container.notifier.is_configured,
    )


@router.put("/telegram", response_model=TelegramSettingsDTO)
def update_telegram(body: TelegramSettingsDTO, container: ContainerDep) -> TelegramSettingsDTO:
    for chat_id in body.chat_ids:
        if not chat_id.strip().lstrip("-").isdigit():
            raise InvalidValueError(f"'{chat_id}' no parece un chat_id de Telegram (debe ser numérico)")
    container.settings_repo.save_telegram_chat_ids(body.chat_ids)
    return get_telegram(container)


@router.post("/telegram/test", status_code=status.HTTP_204_NO_CONTENT)
async def test_telegram(container: ContainerDep) -> None:
    if not container.notifier.is_configured:
        raise HTTPException(status.HTTP_409_CONFLICT, "Falta TELEGRAM_BOT_TOKEN en el .env del servidor")
    try:
        await container.notifier.notify("👋 Prueba desde la Central de Confort: ¡las alertas llegan bien!")
    except RuntimeError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc


# ------------------------------------------------------------ reglas de clima
def _rule_from_body(body: ClimateRuleIn, container: ContainerDep, existing: ClimateRule | None) -> ClimateRule:
    for command_id in (body.on_command_id, body.off_command_id):
        if container.commands.get(command_id) is None:
            raise InvalidValueError(f"El botón {command_id} no existe")
    return ClimateRule(
        id=existing.id if existing else None,
        name=body.name,
        mode=ClimateMode(body.mode),
        enabled=body.enabled,
        sensor_source=body.sensor_source,
        temperature=TemperatureRange(body.target_celsius, body.deadband_celsius),
        on_command_id=body.on_command_id,
        off_command_id=body.off_command_id,
        min_cycle_minutes=body.min_cycle_minutes,
        is_on=existing.is_on if existing else False,
        last_switch_at=existing.last_switch_at if existing else None,
    )


@router.get("/climate-rules", response_model=list[ClimateRuleDTO])
def list_climate_rules(container: ContainerDep) -> list[ClimateRuleDTO]:
    return [ClimateRuleDTO.from_entity(rule) for rule in container.climate_rules.list()]


@router.post("/climate-rules", response_model=ClimateRuleDTO, status_code=status.HTTP_201_CREATED)
def create_climate_rule(body: ClimateRuleIn, container: ContainerDep) -> ClimateRuleDTO:
    rule = container.climate_rules.save(_rule_from_body(body, container, None))
    return ClimateRuleDTO.from_entity(rule)


@router.put("/climate-rules/{rule_id}", response_model=ClimateRuleDTO)
def update_climate_rule(rule_id: int, body: ClimateRuleIn, container: ContainerDep) -> ClimateRuleDTO:
    existing = container.climate_rules.get(rule_id)
    if existing is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Regla inexistente")
    rule = container.climate_rules.save(_rule_from_body(body, container, existing))
    return ClimateRuleDTO.from_entity(rule)


@router.delete("/climate-rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_climate_rule(rule_id: int, container: ContainerDep) -> None:
    if not container.climate_rules.delete(rule_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Regla inexistente")

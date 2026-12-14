"""Composition Root: el ÚNICO lugar que conoce todas las piezas concretas y las enchufa.

Cambiar USB por Ethernet/MQTT, o SQLite por PostgreSQL, es cambiar una línea acá.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from application.use_cases import (
    CaptureDraftStore,
    EvaluateClimateAutomation,
    EvaluateCO2Alerts,
    ProcessTelemetry,
    SaveLearnedCommand,
    SendIRCommand,
    StartIRLearning,
    TestCapturedSignal,
)
from domain.ports import IAuthVerifier, IClock, ISerialGateway
from infrastructure.auth.google_auth_verifier import DevAuthVerifier, GoogleAuthVerifier
from infrastructure.auth.session_manager import SessionManager
from infrastructure.config.clock import SystemClock
from infrastructure.config.settings import Settings
from infrastructure.hardware.arduino_serial_adapter import ArduinoSerialAdapter
from infrastructure.hardware.simulated_gateway import SimulatedGateway
from infrastructure.notifications.telegram_notifier import TelegramNotifierAdapter
from infrastructure.persistence.database import Database
from infrastructure.persistence.sqlite_repositories import (
    SqliteApplianceRepository,
    SqliteClimateRuleRepository,
    SqliteCommandRepository,
    SqliteReadingRepository,
    SqliteSettingsRepository,
)
from presentation.websockets.connection_hub import ConnectionHub


@dataclass
class Container:
    settings: Settings
    clock: IClock
    database: Database
    hub: ConnectionHub
    gateway: ISerialGateway
    notifier: TelegramNotifierAdapter
    readings: SqliteReadingRepository
    appliances: SqliteApplianceRepository
    commands: SqliteCommandRepository
    climate_rules: SqliteClimateRuleRepository
    settings_repo: SqliteSettingsRepository
    google_verifier: IAuthVerifier
    dev_verifier: IAuthVerifier | None
    sessions: SessionManager
    drafts: CaptureDraftStore
    process_telemetry: ProcessTelemetry
    evaluate_alerts: EvaluateCO2Alerts
    evaluate_climate: EvaluateClimateAutomation
    send_command: SendIRCommand
    start_learning: StartIRLearning
    test_capture: TestCapturedSignal
    save_learned: SaveLearnedCommand


def build_gateway(settings: Settings) -> ISerialGateway:
    if settings.serial_port.lower() == "simulator":
        return SimulatedGateway()
    return ArduinoSerialAdapter(settings.serial_port, settings.serial_baud)


def build_container(settings: Settings, gateway: ISerialGateway | None = None) -> Container:
    clock = SystemClock()
    database = Database(settings.database_path)
    hub = ConnectionHub()
    gateway = gateway or build_gateway(settings)

    readings = SqliteReadingRepository(database)
    appliances = SqliteApplianceRepository(database)
    commands = SqliteCommandRepository(database)
    climate_rules = SqliteClimateRuleRepository(database)
    settings_repo = SqliteSettingsRepository(database, settings.initial_chat_ids)

    notifier = TelegramNotifierAdapter(settings.telegram_bot_token, settings_repo.get_telegram_chat_ids)
    allowed = settings.allowed_email_set

    evaluate_alerts = EvaluateCO2Alerts(settings_repo, notifier, hub, clock)
    send_command = SendIRCommand(gateway, appliances, commands, hub, clock)
    evaluate_climate = EvaluateClimateAutomation(climate_rules, send_command, notifier, clock)
    process_telemetry = ProcessTelemetry(readings, settings_repo, evaluate_alerts, evaluate_climate, hub, clock)
    drafts = CaptureDraftStore(clock)

    return Container(
        settings=settings,
        clock=clock,
        database=database,
        hub=hub,
        gateway=gateway,
        notifier=notifier,
        readings=readings,
        appliances=appliances,
        commands=commands,
        climate_rules=climate_rules,
        settings_repo=settings_repo,
        google_verifier=GoogleAuthVerifier(settings.google_client_id, allowed),
        dev_verifier=DevAuthVerifier(allowed) if settings.dev_login_enabled else None,
        sessions=SessionManager(settings.session_secret, timedelta(hours=settings.session_hours), allowed, clock),
        drafts=drafts,
        process_telemetry=process_telemetry,
        evaluate_alerts=evaluate_alerts,
        evaluate_climate=evaluate_climate,
        send_command=send_command,
        start_learning=StartIRLearning(gateway, drafts, hub),
        test_capture=TestCapturedSignal(gateway, drafts),
        save_learned=SaveLearnedCommand(appliances, commands, drafts, clock),
    )

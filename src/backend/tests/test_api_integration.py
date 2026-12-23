"""Test de integración de la API completa (SQLite real en carpeta temporal + FakeGateway)."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from infrastructure.config.settings import Settings
from presentation.main import create_app
from tests.fakes import FakeGateway

ALLOWED = "ana@example.com,juan@example.com"


@pytest.fixture
def client(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        serial_port="simulator",
        database_path=tmp_path / "test.db",
        allowed_emails=ALLOWED,
        session_secret="x" * 40,
        cookie_secure=False,
        dev_login_enabled=True,
        google_client_id="test-client-id",
        frontend_dist=tmp_path / "no-dist",
    )
    gateway = FakeGateway()
    with TestClient(create_app(settings, gateway)) as test_client:
        test_client.gateway = gateway  # type: ignore[attr-defined]
        yield test_client


def login(client: TestClient, email: str = "ana@example.com") -> None:
    response = client.post("/api/auth/dev", json={"credential": email})
    assert response.status_code == 200, response.text


def test_requires_session(client: TestClient) -> None:
    assert client.get("/api/appliances").status_code == 401
    assert client.post("/api/auth/dev", json={"credential": "intruso@example.com"}).status_code == 403


def test_full_ir_wizard_and_remote_flow(client: TestClient) -> None:
    login(client)
    appliance = client.post("/api/appliances", json={"name": "Aire Living", "room": "Living"}).json()

    captured = client.post("/api/ir/learn").json()
    assert captured["protocol"] == "NEC" and captured["code"] == [0, 255, 69] and captured["hex"] == "00 FF 45"

    assert client.post("/api/ir/test", json={"capture_id": captured["capture_id"]}).status_code == 204
    saved = client.post(
        f"/api/appliances/{appliance['id']}/commands",
        json={"name": "Modo Noche", "capture_id": captured["capture_id"]},
    )
    assert saved.status_code == 201, saved.text

    assert saved.json()["hex"] == "00 FF 45"
    sent = client.post(f"/api/commands/{saved.json()['id']}/send").json()
    assert sent["last_command_name"] == "Modo Noche"
    assert sent["commands"][0]["code"] == [0, 255, 69]
    assert len(client.gateway.sent) == 2  # prueba + envío real

    # La captura ya se consumió: no se puede guardar dos veces.
    again = client.post(
        f"/api/appliances/{appliance['id']}/commands",
        json={"name": "Otro", "capture_id": captured["capture_id"]},
    )
    assert again.status_code == 404


def test_telemetry_contract_and_history(client: TestClient) -> None:
    login(client)
    container = client.app.state.container
    client.portal.call(container.process_telemetry.execute, {"type": "telemetry", "co2": 620, "temp": 23.4, "hum": 48.2})
    client.portal.call(
        container.process_telemetry.execute,
        {"type": "telemetry", "node": "dormitorio", "temp": 21.0, "hum": 55.0, "rssi": -80},
    )
    latest = {item["source"]: item for item in client.get("/api/readings/latest").json()}
    assert latest["main"]["co2"] == 620 and latest["main"]["air_quality"] == "good"
    assert latest["dormitorio"]["rssi"] == -80
    history = client.get("/api/readings/history?range=24h").json()
    assert history and history[0]["co2"] == 620


def test_alert_settings_validation(client: TestClient) -> None:
    login(client)
    bad = {"enabled": True, "warning_ppm": 1500, "critical_ppm": 1400, "reset_ppm": 850,
           "cooldown_minutes": 30, "notify_recovery": True}
    assert client.put("/api/settings/alerts", json=bad).status_code == 422
    good = {**bad, "warning_ppm": 1100}
    assert client.put("/api/settings/alerts", json=good).json()["warning_ppm"] == 1100

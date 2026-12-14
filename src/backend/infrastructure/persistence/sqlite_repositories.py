"""Implementaciones SQLite de los puertos de persistencia."""
from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime

from domain.entities import AlertRule, AlertState, Appliance, ClimateMode, ClimateRule, RemoteCommand, SensorReading
from domain.ports import (
    HistoryPoint,
    IApplianceRepository,
    IClimateRuleRepository,
    ICommandRepository,
    IReadingRepository,
    ISettingsRepository,
)
from domain.value_objects import AirQuality, CO2Level, IRSignal, TemperatureRange
from infrastructure.persistence.database import Database


def _to_iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _from_iso(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


# ----------------------------------------------------------------- lecturas
class SqliteReadingRepository(IReadingRepository):
    def __init__(self, database: Database) -> None:
        self._db = database

    def add(self, reading: SensorReading) -> None:
        with self._db.transaction() as connection:
            connection.execute(
                "INSERT INTO readings (source, ts, co2, temp, hum, rssi) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    reading.source,
                    int(reading.timestamp.timestamp()),
                    reading.co2.ppm if reading.co2 else None,
                    reading.temperature_celsius,
                    reading.humidity_percent,
                    reading.rssi_dbm,
                ),
            )

    def latest_by_source(self) -> list[SensorReading]:
        rows = self._db.query(
            """
            SELECT r.* FROM readings r
            JOIN (SELECT source, MAX(id) AS max_id FROM readings GROUP BY source) last
              ON r.id = last.max_id
            ORDER BY r.source
            """
        )
        return [self._to_entity(row) for row in rows]

    def history(self, source: str, since: datetime, bucket_seconds: int) -> list[HistoryPoint]:
        rows = self._db.query(
            """
            SELECT (ts / ?) * ? AS bucket, AVG(co2) AS co2, AVG(temp) AS temp, AVG(hum) AS hum
            FROM readings
            WHERE source = ? AND ts >= ?
            GROUP BY bucket
            ORDER BY bucket
            """,
            (bucket_seconds, bucket_seconds, source, int(since.timestamp())),
        )
        return [
            HistoryPoint(
                timestamp=datetime.fromtimestamp(row["bucket"], UTC),
                co2=round(row["co2"], 0) if row["co2"] is not None else None,
                temperature_celsius=round(row["temp"], 2) if row["temp"] is not None else None,
                humidity_percent=round(row["hum"], 1) if row["hum"] is not None else None,
            )
            for row in rows
        ]

    def purge_older_than(self, cutoff: datetime) -> int:
        with self._db.transaction() as connection:
            cursor = connection.execute("DELETE FROM readings WHERE ts < ?", (int(cutoff.timestamp()),))
            return cursor.rowcount

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> SensorReading:
        return SensorReading(
            source=row["source"],
            timestamp=datetime.fromtimestamp(row["ts"], UTC),
            temperature_celsius=row["temp"],
            humidity_percent=row["hum"],
            co2=CO2Level(row["co2"]) if row["co2"] is not None else None,
            rssi_dbm=row["rssi"],
        )


# ----------------------------------------------------------- electrodomésticos
class SqliteApplianceRepository(IApplianceRepository):
    def __init__(self, database: Database) -> None:
        self._db = database

    def list(self) -> list[Appliance]:
        return [self._to_entity(row) for row in self._db.query("SELECT * FROM appliances ORDER BY room, name")]

    def get(self, appliance_id: int) -> Appliance | None:
        rows = self._db.query("SELECT * FROM appliances WHERE id = ?", (appliance_id,))
        return self._to_entity(rows[0]) if rows else None

    def save(self, appliance: Appliance) -> Appliance:
        values = (appliance.name, appliance.room, appliance.last_command_name, _to_iso(appliance.last_command_at))
        with self._db.transaction() as connection:
            if appliance.id is None:
                cursor = connection.execute(
                    "INSERT INTO appliances (name, room, last_command_name, last_command_at) VALUES (?, ?, ?, ?)",
                    values,
                )
                appliance.id = cursor.lastrowid
            else:
                connection.execute(
                    "UPDATE appliances SET name = ?, room = ?, last_command_name = ?, last_command_at = ? WHERE id = ?",
                    (*values, appliance.id),
                )
        return appliance

    def delete(self, appliance_id: int) -> bool:
        with self._db.transaction() as connection:
            return connection.execute("DELETE FROM appliances WHERE id = ?", (appliance_id,)).rowcount > 0

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> Appliance:
        return Appliance(
            id=row["id"],
            name=row["name"],
            room=row["room"],
            last_command_name=row["last_command_name"],
            last_command_at=_from_iso(row["last_command_at"]),
        )


# ---------------------------------------------------------------- comandos
class SqliteCommandRepository(ICommandRepository):
    def __init__(self, database: Database) -> None:
        self._db = database

    def list(self, appliance_id: int | None = None) -> list[RemoteCommand]:
        if appliance_id is None:
            rows = self._db.query("SELECT * FROM commands ORDER BY appliance_id, id")
        else:
            rows = self._db.query("SELECT * FROM commands WHERE appliance_id = ? ORDER BY id", (appliance_id,))
        return [self._to_entity(row) for row in rows]

    def get(self, command_id: int) -> RemoteCommand | None:
        rows = self._db.query("SELECT * FROM commands WHERE id = ?", (command_id,))
        return self._to_entity(rows[0]) if rows else None

    def find_by_name(self, appliance_id: int, name: str) -> RemoteCommand | None:
        rows = self._db.query(
            "SELECT * FROM commands WHERE appliance_id = ? AND name = ? COLLATE NOCASE", (appliance_id, name)
        )
        return self._to_entity(rows[0]) if rows else None

    def save(self, command: RemoteCommand) -> RemoteCommand:
        values = (
            command.appliance_id,
            command.name,
            command.signal.frequency_khz,
            json.dumps(list(command.signal.pulses)),
            _to_iso(command.created_at),
        )
        with self._db.transaction() as connection:
            if command.id is None:
                cursor = connection.execute(
                    "INSERT INTO commands (appliance_id, name, freq, pulses, created_at) VALUES (?, ?, ?, ?, ?)",
                    values,
                )
                command.id = cursor.lastrowid
            else:
                connection.execute(
                    "UPDATE commands SET appliance_id = ?, name = ?, freq = ?, pulses = ?, created_at = ? WHERE id = ?",
                    (*values, command.id),
                )
        return command

    def delete(self, command_id: int) -> bool:
        with self._db.transaction() as connection:
            return connection.execute("DELETE FROM commands WHERE id = ?", (command_id,)).rowcount > 0

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> RemoteCommand:
        return RemoteCommand(
            id=row["id"],
            appliance_id=row["appliance_id"],
            name=row["name"],
            signal=IRSignal.from_list(row["freq"], json.loads(row["pulses"])),
            created_at=_from_iso(row["created_at"]) or datetime.now(UTC),
        )


# ------------------------------------------------------------ reglas de clima
class SqliteClimateRuleRepository(IClimateRuleRepository):
    def __init__(self, database: Database) -> None:
        self._db = database

    def list(self) -> list[ClimateRule]:
        return [self._to_entity(row) for row in self._db.query("SELECT * FROM climate_rules ORDER BY id")]

    def get(self, rule_id: int) -> ClimateRule | None:
        rows = self._db.query("SELECT * FROM climate_rules WHERE id = ?", (rule_id,))
        return self._to_entity(rows[0]) if rows else None

    def save(self, rule: ClimateRule) -> ClimateRule:
        values = (
            rule.name,
            rule.mode.value,
            int(rule.enabled),
            rule.sensor_source,
            rule.temperature.target_celsius,
            rule.temperature.deadband_celsius,
            rule.on_command_id,
            rule.off_command_id,
            rule.min_cycle_minutes,
            int(rule.is_on),
            _to_iso(rule.last_switch_at),
        )
        with self._db.transaction() as connection:
            if rule.id is None:
                cursor = connection.execute(
                    """INSERT INTO climate_rules (name, mode, enabled, sensor_source, target_celsius,
                       deadband_celsius, on_command_id, off_command_id, min_cycle_minutes, is_on, last_switch_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    values,
                )
                rule.id = cursor.lastrowid
            else:
                connection.execute(
                    """UPDATE climate_rules SET name = ?, mode = ?, enabled = ?, sensor_source = ?,
                       target_celsius = ?, deadband_celsius = ?, on_command_id = ?, off_command_id = ?,
                       min_cycle_minutes = ?, is_on = ?, last_switch_at = ? WHERE id = ?""",
                    (*values, rule.id),
                )
        return rule

    def delete(self, rule_id: int) -> bool:
        with self._db.transaction() as connection:
            return connection.execute("DELETE FROM climate_rules WHERE id = ?", (rule_id,)).rowcount > 0

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> ClimateRule:
        return ClimateRule(
            id=row["id"],
            name=row["name"],
            mode=ClimateMode(row["mode"]),
            enabled=bool(row["enabled"]),
            sensor_source=row["sensor_source"],
            temperature=TemperatureRange(row["target_celsius"], row["deadband_celsius"]),
            on_command_id=row["on_command_id"],
            off_command_id=row["off_command_id"],
            min_cycle_minutes=row["min_cycle_minutes"],
            is_on=bool(row["is_on"]),
            last_switch_at=_from_iso(row["last_switch_at"]),
        )


# ------------------------------------------------------------- configuración
class SqliteSettingsRepository(ISettingsRepository):
    def __init__(self, database: Database, initial_chat_ids: list[str] | None = None) -> None:
        self._db = database
        if initial_chat_ids and self._get("telegram_chat_ids") is None:
            self._set("telegram_chat_ids", initial_chat_ids)

    def _get(self, key: str) -> object | None:
        rows = self._db.query("SELECT value FROM settings WHERE key = ?", (key,))
        return json.loads(rows[0]["value"]) if rows else None

    def _set(self, key: str, value: object) -> None:
        with self._db.transaction() as connection:
            connection.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, json.dumps(value)),
            )

    def get_alert_rule(self) -> AlertRule:
        stored = self._get("alert_rule")
        return AlertRule(**stored) if isinstance(stored, dict) else AlertRule()

    def save_alert_rule(self, rule: AlertRule) -> None:
        self._set("alert_rule", rule.__dict__)

    def get_alert_state(self) -> AlertState:
        stored = self._get("alert_state")
        if not isinstance(stored, dict):
            return AlertState()
        last_level = stored.get("last_notified_level")
        return AlertState(
            level=AirQuality(stored["level"]),
            last_notified_at=_from_iso(stored.get("last_notified_at")),
            last_notified_level=AirQuality(last_level) if last_level else None,
        )

    def save_alert_state(self, state: AlertState) -> None:
        self._set(
            "alert_state",
            {
                "level": state.level.value,
                "last_notified_at": _to_iso(state.last_notified_at),
                "last_notified_level": state.last_notified_level.value if state.last_notified_level else None,
            },
        )

    def get_telegram_chat_ids(self) -> list[str]:
        stored = self._get("telegram_chat_ids")
        return [str(chat) for chat in stored] if isinstance(stored, list) else []

    def save_telegram_chat_ids(self, chat_ids: list[str]) -> None:
        self._set("telegram_chat_ids", [chat.strip() for chat in chat_ids if chat.strip()])

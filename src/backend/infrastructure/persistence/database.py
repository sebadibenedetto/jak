"""Conexión SQLite y esquema. Repositorio "puro" (sqlite3 de la librería estándar).

¿Por qué no SQLAlchemy? Para un hogar alcanza y sobra con SQL plano: cero
dependencias, un único archivo .db fácil de respaldar, y si mañana migrás a
PostgreSQL solo reescribís esta carpeta (los puertos no cambian).
"""
from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    source      TEXT    NOT NULL,
    ts          INTEGER NOT NULL,          -- epoch en segundos (UTC)
    co2         INTEGER,
    temp        REAL    NOT NULL,
    hum         REAL,
    rssi        INTEGER
);
CREATE INDEX IF NOT EXISTS idx_readings_source_ts ON readings(source, ts);

CREATE TABLE IF NOT EXISTS appliances (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    name               TEXT NOT NULL,
    room               TEXT NOT NULL,
    last_command_name  TEXT,
    last_command_at    TEXT
);

CREATE TABLE IF NOT EXISTS commands (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    appliance_id  INTEGER NOT NULL REFERENCES appliances(id) ON DELETE CASCADE,
    name          TEXT    NOT NULL,
    protocol      TEXT    NOT NULL DEFAULT 'NEC',
    code          TEXT    NOT NULL,        -- JSON: [0,255,69] = addr_hi, addr_lo, cmd
    created_at    TEXT    NOT NULL,
    UNIQUE (appliance_id, name)
);

CREATE TABLE IF NOT EXISTS climate_rules (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    name               TEXT    NOT NULL,
    mode               TEXT    NOT NULL CHECK (mode IN ('cool', 'heat')),
    enabled            INTEGER NOT NULL,
    sensor_source      TEXT    NOT NULL,
    target_celsius     REAL    NOT NULL,
    deadband_celsius   REAL    NOT NULL,
    on_command_id      INTEGER NOT NULL REFERENCES commands(id) ON DELETE CASCADE,
    off_command_id     INTEGER NOT NULL REFERENCES commands(id) ON DELETE CASCADE,
    min_cycle_minutes  INTEGER NOT NULL,
    is_on              INTEGER NOT NULL DEFAULT 0,
    last_switch_at     TEXT
);

CREATE TABLE IF NOT EXISTS settings (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL                   -- JSON
);
"""


class Database:
    """Una conexión compartida protegida por lock (SQLite + un solo proceso = simple y robusto)."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA journal_mode=WAL")   # lecturas y escrituras concurrentes
        self._connection.execute("PRAGMA foreign_keys=ON")
        self._connection.execute("PRAGMA synchronous=NORMAL")
        self._connection.executescript(SCHEMA)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            self._connection.execute("BEGIN")
            try:
                yield self._connection
                self._connection.execute("COMMIT")
            except BaseException:
                self._connection.execute("ROLLBACK")
                raise

    def query(self, sql: str, parameters: tuple[object, ...] = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._connection.execute(sql, parameters).fetchall()

    def close(self) -> None:
        with self._lock:
            self._connection.close()

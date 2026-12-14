"""Reloj del sistema (adaptador de IClock)."""
from __future__ import annotations

from datetime import UTC, datetime

from domain.ports import IClock


class SystemClock(IClock):
    def now(self) -> datetime:
        return datetime.now(UTC)

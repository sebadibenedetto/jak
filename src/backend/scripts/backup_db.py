#!/usr/bin/env python3
"""Respaldo en caliente de la base SQLite (seguro aunque el backend esté escribiendo).

Usa la API de backup de SQLite (no un simple copy, que podría copiar un archivo
a medio escribir) y conserva los últimos N respaldos.

Uso:
    python scripts/backup_db.py --db data/central.db --dest D:/respaldos --keep 14
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from datetime import datetime
from pathlib import Path


def backup(database: Path, destination: Path, keep: int) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / f"central-{datetime.now():%Y%m%d-%H%M%S}.db"

    source = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    copy = sqlite3.connect(target)
    with copy:
        source.backup(copy)
    source.close()

    check = copy.execute("PRAGMA integrity_check").fetchone()[0]
    copy.close()
    if check != "ok":
        target.unlink(missing_ok=True)
        raise RuntimeError(f"El respaldo no pasó integrity_check: {check}")

    backups = sorted(destination.glob("central-*.db"))
    for old in backups[:-keep]:
        old.unlink()
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description="Respaldo de la base de la Central de Confort")
    parser.add_argument("--db", type=Path, default=Path(__file__).resolve().parents[1] / "data" / "central.db")
    parser.add_argument("--dest", type=Path, required=True)
    parser.add_argument("--keep", type=int, default=14)
    args = parser.parse_args()
    if not args.db.exists():
        print(f"No existe la base {args.db}", file=sys.stderr)
        return 1
    target = backup(args.db, args.dest, args.keep)
    print(f"Respaldo OK: {target} ({target.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

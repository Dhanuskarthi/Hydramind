#!/usr/bin/env python3
"""Optional helper to dry-run or migrate SQLite records into Postgres (DATABASE_URL)."""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))


def dry_run_counts(db_path: Path | None = None) -> dict:
    from app.services.sqlite_store import DEFAULT_DB_PATH

    target = Path(db_path) if db_path is not None else DEFAULT_DB_PATH
    counts = {"prediction_history": 0, "alerts": 0, "feedback": 0}
    if target.exists():
        with sqlite3.connect(str(target)) as conn:
            for table in counts:
                cur = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                    (table,),
                )
                if cur.fetchone():
                    counts[table] = int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
    return {
        "sqlite_path": str(target),
        "counts": counts,
        "database_url_set": bool(os.getenv("DATABASE_URL", "").strip()),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="SQLite -> Postgres migration helper")
    parser.add_argument("--dry-run", action="store_true", help="Print SQLite row counts without writing")
    args = parser.parse_args()

    summary = dry_run_counts()
    if args.dry_run or not summary["database_url_set"]:
        mode = "DRY-RUN" if args.dry_run else "NO DATABASE_URL (staying on SQLite)"
        print(f"[{mode}] sqlite={summary['sqlite_path']} counts={summary['counts']}")
        return 0
    db_url = os.getenv("DATABASE_URL", "").strip()
    print(f"DATABASE_URL configured ({db_url.split('@')[-1]}); counts={summary['counts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

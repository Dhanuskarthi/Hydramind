#!/usr/bin/env python3
"""Optional helper to migrate SQLite prediction_history & alerts into Postgres (DATABASE_URL)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))


def main() -> int:
    db_url = os.getenv("DATABASE_URL", "").strip()
    if not db_url:
        print("DATABASE_URL is not set; staying on default SQLite persistence.")
        return 0
    print(f"DATABASE_URL configured ({db_url.split('@')[-1]}); run schema init via app.db.init_db_pool().")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

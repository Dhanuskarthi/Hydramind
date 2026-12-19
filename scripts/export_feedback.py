#!/usr/bin/env python3
"""Export anonymous citizen/planner feedback from SQLite to CSV."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))
from app.services.sqlite_store import list_feedback  # noqa: E402


def export_to_csv(out_path: Path = REPO_ROOT / "docs" / "feedback_export.csv") -> int:
    rows = list_feedback(limit=5000)
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["id", "rating", "comment", "actually_affected", "district", "created_at"],
            extrasaction="ignore",
        )
        writer.writeheader()
        for r in rows:
            writer.writerow(r)
    return len(rows)


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO_ROOT / "docs" / "feedback_export.csv"
    n = export_to_csv(out)
    print(f"Exported {n} feedback rows -> {out}")

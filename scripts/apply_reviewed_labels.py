#!/usr/bin/env python3
"""Apply human reviewer_decision entries from verification_queue.csv to events_real.csv safely."""
from __future__ import annotations

import csv
import shutil
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
LABELS_DIR = REPO_ROOT / "ml_models" / "labels"
EVENTS_CSV = LABELS_DIR / "events_real.csv"
QUEUE_CSV = LABELS_DIR / "verification_queue.csv"
BACKUP_CSV = LABELS_DIR / "events_real.backup.csv"
CHANGES_CSV = LABELS_DIR / "ml_labels_changes.csv"

ALLOWED_DECISIONS = {"yes", "partial", "no"}


def apply_reviewed_labels(
    events_csv: Path = EVENTS_CSV,
    queue_csv: Path = QUEUE_CSV,
    backup_csv: Path = BACKUP_CSV,
    changes_csv: Path = CHANGES_CSV,
    review_date: str | None = None,
) -> dict:
    if not events_csv.exists() or not queue_csv.exists():
        raise FileNotFoundError("events_real.csv or verification_queue.csv not found.")

    today_str = review_date or date.today().isoformat()

    decisions: dict[str, dict[str, str]] = {}
    with queue_csv.open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            dec = str(r.get("reviewer_decision", "")).strip().lower()
            if not dec:
                continue
            if dec not in ALLOWED_DECISIONS:
                raise ValueError(f"{r['event_id']}: invalid reviewer_decision '{dec}' (must be yes/partial/no)")
            quote = str(r.get("evidence_quote", "")).strip()
            if dec == "yes" and not quote:
                raise ValueError(f"{r['event_id']}: reviewer_decision='yes' requires non-empty evidence_quote")
            decisions[r["event_id"]] = {
                "decision": dec,
                "quote": quote,
                "notes": str(r.get("reviewer_notes", "")).strip(),
            }

    shutil.copy2(events_csv, backup_csv)

    with events_csv.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        event_rows = list(reader)

    changes: list[dict[str, str]] = []
    for row in event_rows:
        eid = row["event_id"]
        if eid not in decisions:
            continue
        info = decisions[eid]
        old_ver = row.get("verified", "")
        old_note = row.get("evidence_note", "")
        new_ver = info["decision"]
        suffix = f" [reviewed {today_str}: {info['quote']}]" if info["quote"] else f" [reviewed {today_str}]"
        if info["notes"]:
            suffix += f" ({info['notes']})"
        new_note = (old_note + suffix).strip()
        row["verified"] = new_ver
        row["evidence_note"] = new_note
        changes.append({
            "event_id": eid,
            "old_verified": old_ver,
            "new_verified": new_ver,
            "review_date": today_str,
            "evidence_quote": info["quote"],
        })

    with events_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(event_rows)

    with changes_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["event_id", "old_verified", "new_verified", "review_date", "evidence_quote"],
        )
        writer.writeheader()
        writer.writerows(changes)

    return {
        "updated_count": len(changes),
        "backup_path": str(backup_csv),
        "changes_path": str(changes_csv),
    }


if __name__ == "__main__":
    res = apply_reviewed_labels()
    print(res)

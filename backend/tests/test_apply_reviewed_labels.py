"""Offline tests for scripts/apply_reviewed_labels.py."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from apply_reviewed_labels import apply_reviewed_labels  # noqa: E402


def _write_sample(tmp_path: Path, quote: str, decision: str) -> tuple[Path, Path]:
    events = tmp_path / "events_real.csv"
    events.write_text(
        "event_id,date,lat,lon,district,location_precision,hazard,source_name,"
        "source_url,access_date,verified,evidence_note,is_example\n"
        "E1,2019-08-09,11.4,76.7,Nilgiris,point,landslide,S1,https://example.org/1,2026-12-20,partial,orig1,false\n"
        "E2,2022-08-18,11.5,76.5,Nilgiris,point,landslide,S2,https://example.org/2,2026-12-20,partial,orig2,false\n",
        encoding="utf-8",
    )
    queue = tmp_path / "verification_queue.csv"
    queue.write_text(
        "event_id,date,district,hazard,location_precision,source_url,audit_status,"
        "evidence_quote,page_mentions_place,page_mentions_date,suggested_verdict,reviewer_decision,reviewer_notes\n"
        f"E1,2019-08-09,Nilgiris,landslide,point,https://example.org/1,needs_review,{quote},y,y,yes,{decision},ok\n"
        "E2,2022-08-18,Nilgiris,landslide,point,https://example.org/2,needs_review,,n,n,no,,\n",
        encoding="utf-8",
    )
    return events, queue


def test_apply_refuses_yes_without_evidence_quote(tmp_path: Path):
    events, queue = _write_sample(tmp_path, quote="", decision="yes")
    with pytest.raises(ValueError, match="evidence_quote"):
        apply_reviewed_labels(
            events_csv=events,
            queue_csv=queue,
            backup_csv=tmp_path / "events_real.backup.csv",
            changes_csv=tmp_path / "ml_labels_changes.csv",
        )


def test_apply_preserves_untouched_rows_and_writes_backup_and_changelog(tmp_path: Path):
    events, queue = _write_sample(tmp_path, quote="Nilgiris landslide on 2019-08-09", decision="yes")
    backup = tmp_path / "events_real.backup.csv"
    changes = tmp_path / "ml_labels_changes.csv"

    res = apply_reviewed_labels(
        events_csv=events,
        queue_csv=queue,
        backup_csv=backup,
        changes_csv=changes,
        review_date="2026-12-20",
    )
    assert res["updated_count"] == 1
    assert backup.exists()

    with events.open("r", encoding="utf-8") as f:
        rows = {r["event_id"]: r for r in csv.DictReader(f)}
    assert rows["E1"]["verified"] == "yes"
    assert "[reviewed 2026-12-20: Nilgiris landslide on 2019-08-09]" in rows["E1"]["evidence_note"]
    assert rows["E2"]["verified"] == "partial"
    assert rows["E2"]["evidence_note"] == "orig2"

    with changes.open("r", encoding="utf-8") as f:
        clog = list(csv.DictReader(f))
    assert len(clog) == 1
    assert clog[0]["event_id"] == "E1" and clog[0]["new_verified"] == "yes"

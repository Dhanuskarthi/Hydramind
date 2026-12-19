"""Offline tests for ml_models/audit_labels.py using saved HTML fixtures (no network)."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "ml_models"))

from audit_labels import audit_row, run_label_audit  # noqa: E402


def test_audit_row_confirmed_unreachable_and_flagged():
    def fake_fetcher(url: str) -> tuple[int | None, str]:
        if "confirmed" in url:
            return 200, "<html><body><h1>Nilgiris heavy rainfall landslide in August 2019</h1></body></html>"
        if "mismatch" in url:
            return 200, "<html><body><p>Chennai coastal bulletin 2021</p></body></html>"
        return None, ""

    ok = audit_row(
        {
            "event_id": "E1",
            "date": "2019-08-09",
            "district": "Nilgiris",
            "verified": "yes",
            "source_url": "https://example.org/confirmed",
        },
        fetcher=fake_fetcher,
    )
    assert ok["audit_status"] == "confirmed"
    assert ok["mentions_location"] == "true"
    assert ok["mentions_year"] == "true"
    assert ok["flagged_for_review"] == "false"

    unreach = audit_row(
        {
            "event_id": "E2",
            "date": "2023-11-23",
            "district": "Nilgiris",
            "verified": "yes",
            "source_url": "https://example.org/down",
        },
        fetcher=fake_fetcher,
    )
    assert unreach["audit_status"] == "unverified (unreachable)"
    assert unreach["flagged_for_review"] == "true"

    mismatch = audit_row(
        {
            "event_id": "E3",
            "date": "2019-08-09",
            "district": "Nilgiris",
            "verified": "yes",
            "source_url": "https://example.org/mismatch",
        },
        fetcher=fake_fetcher,
    )
    assert mismatch["audit_status"] == "needs_review (location/year not found)"
    assert mismatch["flagged_for_review"] == "true"


def test_run_label_audit_writes_report_and_skips_examples(tmp_path: Path):
    (tmp_path / "labels_example.csv").write_text(
        "event_id,date,district,verified,source_url,is_example\n"
        "EX1,2019-08-09,Nilgiris,yes,https://example.org/ex,true\n",
        encoding="utf-8",
    )
    (tmp_path / "labels_real.csv").write_text(
        "event_id,date,district,verified,source_url,is_example\n"
        "R1,2019-08-09,Nilgiris,yes,https://example.org/ok,false\n",
        encoding="utf-8",
    )
    out_csv = tmp_path / "audit_report.csv"

    def fake_fetcher(_url: str) -> tuple[int | None, str]:
        return 200, "<html><body>Nilgiris flood 2019</body></html>"

    rows = run_label_audit(labels_dir=tmp_path, out_path=out_csv, fetcher=fake_fetcher)
    assert len(rows) == 1
    assert rows[0]["event_id"] == "R1"
    with out_csv.open("r", encoding="utf-8") as f:
        saved = list(csv.DictReader(f))
    assert len(saved) == 1 and saved[0]["audit_status"] == "confirmed"

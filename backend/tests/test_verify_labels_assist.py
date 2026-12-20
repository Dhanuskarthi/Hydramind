"""Offline fixture tests for scripts/verify_labels_assist.py (HTML and PDF text, no network)."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from verify_labels_assist import evaluate_text_against_row, run_verify_assist  # noqa: E402


def test_evaluate_text_verdict_paths_and_quote_limit():
    row = {"event_id": "E1", "date": "2019-08-09", "district": "Nilgiris"}

    # yes: place and exact date in same passage, quote <= 25 words
    yes_res = evaluate_text_against_row(
        "Heavy monsoon rain hit Nilgiris on 2019-08-09 causing landslides near Coonoor and Ooty.",
        row,
    )
    assert yes_res["suggested_verdict"] == "yes"
    assert yes_res["page_mentions_place"] == "y"
    assert yes_res["page_mentions_date"] == "y"
    assert 1 <= len(yes_res["evidence_quote"].split()) <= 25

    # partial: place found, exact date missing
    part_res = evaluate_text_against_row(
        "GSI Landslide Inventory dataset for Nilgiris and Western Ghats.",
        row,
    )
    assert part_res["suggested_verdict"] == "partial"
    assert part_res["page_mentions_place"] == "y"
    assert part_res["page_mentions_date"] == "n"

    # no: reachable page about different place and year
    no_res = evaluate_text_against_row(
        "Cyclone bulletin for Odisha coast in October 2013.",
        row,
    )
    assert no_res["suggested_verdict"] == "no"

    # manual_check: unreadable / image-only PDF
    mc_res = evaluate_text_against_row("", row, is_unreadable=True)
    assert mc_res["suggested_verdict"] == "manual_check"
    assert mc_res["evidence_quote"] == ""


def test_run_verify_assist_queue_sorting_and_pdf_fallback(tmp_path: Path):
    events = tmp_path / "events_real.csv"
    events.write_text(
        "event_id,date,lat,lon,district,location_precision,hazard,source_name,"
        "source_url,access_date,verified,evidence_note,is_example\n"
        "Y1,2019-08-09,11.4,76.7,Nilgiris,point,landslide,S1,"
        "https://b.example.org/ok,2026-12-20,yes,already verified,false\n"
        "P1,2019-08-09,11.4,76.7,Nilgiris,point,landslide,S2,"
        "https://z.example.org/page,2026-12-20,partial,note,false\n"
        "P2,2022-08-18,11.5,76.5,Nilgiris,taluk,landslide,S3,"
        "https://a.example.org/scan.pdf,2026-12-20,partial,note,false\n",
        encoding="utf-8",
    )
    audit = tmp_path / "audit_report.csv"
    audit.write_text(
        "event_id,source_url,http_status,mentions_location,mentions_year,audit_status,flagged_for_review\n"
        "P1,https://z.example.org/page,200,true,true,confirmed,false\n"
        "P2,https://a.example.org/scan.pdf,200,false,false,needs_review,false\n",
        encoding="utf-8",
    )
    queue_csv = tmp_path / "verification_queue.csv"
    cache_dir = tmp_path / "cache"

    def fake_fetcher(url: str) -> tuple[int | None, str, bytes]:
        if url.endswith(".pdf"):
            return 200, "application/pdf", b"%PDF-1.4 image-only"
        return 200, "text/html", b"<html><body>Nilgiris landslide on 09 August 2019.</body></html>"

    summary = run_verify_assist(
        events_csv=events,
        audit_csv=audit,
        out_csv=queue_csv,
        cache_dir=cache_dir,
        fetcher=fake_fetcher,
        rate_limit_sec=0.0,
    )
    assert summary["total_queued"] == 2
    assert summary["verdict_counts"] == {"manual_check": 1, "yes": 1}

    with queue_csv.open("r", encoding="utf-8") as f:
        qrows = list(csv.DictReader(f))
    # Sorted by domain: a.example.org before z.example.org
    assert qrows[0]["event_id"] == "P2" and qrows[0]["suggested_verdict"] == "manual_check"
    assert qrows[1]["event_id"] == "P1" and qrows[1]["suggested_verdict"] == "yes"
    assert qrows[1]["reviewer_decision"] == ""

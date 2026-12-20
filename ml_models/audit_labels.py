#!/usr/bin/env python3
"""Audit source_url references in ml_models/labels/*.csv and write ml_models/labels/audit_report.csv."""
from __future__ import annotations

import csv
import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parent.parent
LABELS_DIR = REPO_ROOT / "ml_models" / "labels"
AUDIT_REPORT_PATH = LABELS_DIR / "audit_report.csv"


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []
        self._skip = False

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in {"script", "style"}:
            self._skip = True

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"}:
            self._skip = False

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self._parts.append(data)

    def get_text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self._parts)).strip()


def html_to_text(html: str) -> str:
    parser = _TextExtractor()
    parser.feed(html or "")
    return parser.get_text()


def default_fetcher(url: str, timeout: float = 10.0) -> tuple[int | None, str]:
    req = Request(url, headers={"User-Agent": "HydraMind-LabelAudit/1.0"})
    try:
        with urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return int(getattr(resp, "status", 200)), raw
    except HTTPError as exc:
        return int(exc.code), ""
    except (URLError, OSError, ValueError):
        return None, ""


def audit_row(
    row: dict[str, str],
    fetcher: Callable[[str], tuple[int | None, str]] = default_fetcher,
) -> dict[str, str]:
    url = str(row.get("source_url", "")).strip()
    location = str(row.get("district", "")).strip()
    date_str = str(row.get("date", "")).strip()
    year = date_str[:4] if len(date_str) >= 4 else ""
    verified = str(row.get("verified", "")).strip().lower()

    if not url.startswith(("http://", "https://")):
        return {
            "event_id": str(row.get("event_id", "")),
            "source_url": url,
            "http_status": "N/A",
            "mentions_location": "false",
            "mentions_year": "false",
            "audit_status": "unverified (unreachable)",
            "flagged_for_review": "true" if verified == "yes" else "false",
        }

    status_code, html = fetcher(url)
    if status_code is None or status_code >= 400:
        audit_status = "unverified (unreachable)"
        mentions_loc = False
        mentions_yr = False
    else:
        text_lower = html_to_text(html).lower()
        mentions_loc = bool(location) and (location.lower() in text_lower)
        mentions_yr = bool(year) and (year in text_lower)
        if mentions_loc and mentions_yr:
            audit_status = "confirmed"
        else:
            audit_status = "needs_review (location/year not found)"

    flagged = (verified == "yes") and (audit_status != "confirmed")
    return {
        "event_id": str(row.get("event_id", "")),
        "source_url": url,
        "http_status": str(status_code) if status_code is not None else "unreachable",
        "mentions_location": "true" if mentions_loc else "false",
        "mentions_year": "true" if mentions_yr else "false",
        "audit_status": audit_status,
        "flagged_for_review": "true" if flagged else "false",
    }


def run_label_audit(
    labels_dir: Path = LABELS_DIR,
    out_path: Path = AUDIT_REPORT_PATH,
    fetcher: Callable[[str], tuple[int | None, str]] = default_fetcher,
) -> list[dict[str, str]]:
    csv_files = sorted(
        p
        for p in labels_dir.glob("*.csv")
        if p.name
        not in {
            "labels_template.csv",
            "labels_example.csv",
            "audit_report.csv",
            "verification_queue.csv",
            "events_real.backup.csv",
            "ml_labels_changes.csv",
            "gsi_match_report.csv",
        }
    )
    results: list[dict[str, str]] = []
    for path in csv_files:
        with path.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if str(row.get("is_example", "")).strip().lower() == "true":
                    continue
                results.append(audit_row(row, fetcher=fetcher))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "event_id",
        "source_url",
        "http_status",
        "mentions_location",
        "mentions_year",
        "audit_status",
        "flagged_for_review",
    ]
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)
    return results


if __name__ == "__main__":
    rows = run_label_audit()
    if not rows:
        print("No filled real-label CSV found in ml_models/labels/ (only template/example present).")
    else:
        flagged = sum(1 for r in rows if r["flagged_for_review"] == "true")
        print(f"Audited {len(rows)} rows -> {AUDIT_REPORT_PATH} (flagged_for_review={flagged})")

#!/usr/bin/env python3
"""Build ml_models/labels/verification_queue.csv and assist human review with cached text/quote extraction."""
from __future__ import annotations

import csv
import hashlib
import io
import re
import time
from collections import Counter
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parent.parent
LABELS_DIR = REPO_ROOT / "ml_models" / "labels"
EVENTS_CSV = LABELS_DIR / "events_real.csv"
AUDIT_CSV = LABELS_DIR / "audit_report.csv"
QUEUE_CSV = LABELS_DIR / "verification_queue.csv"
CACHE_DIR = LABELS_DIR / "cache"

QUEUE_COLUMNS = [
    "event_id",
    "date",
    "district",
    "hazard",
    "location_precision",
    "source_url",
    "audit_status",
    "evidence_quote",
    "page_mentions_place",
    "page_mentions_date",
    "suggested_verdict",
    "reviewer_decision",
    "reviewer_notes",
]


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []
        self._skip = False

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in {"script", "style", "noscript"}:
            self._skip = True

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"}:
            self._skip = False

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self._parts.append(data)

    def get_text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self._parts)).strip()


def extract_html_text(html: str) -> str:
    parser = _HTMLTextExtractor()
    parser.feed(html or "")
    return parser.get_text()


def extract_pdf_text(raw_bytes: bytes) -> str:
    """Extract text from PDF bytes if pypdf/pymupdf is available; return '' if image-only or unsupported."""
    for mod_name in ("pypdf", "PyPDF2"):
        try:
            mod = __import__(mod_name)
            reader = mod.PdfReader(io.BytesIO(raw_bytes))
            pages = [p.extract_text() or "" for p in reader.pages]
            return re.sub(r"\s+", " ", " ".join(pages)).strip()
        except Exception:
            pass
    try:
        fitz = __import__("fitz")
        doc = fitz.open(stream=raw_bytes, filetype="pdf")
        pages = [page.get_text() for page in doc]
        return re.sub(r"\s+", " ", " ".join(pages)).strip()
    except Exception:
        return ""


def default_fetcher(url: str, timeout: float = 12.0) -> tuple[int | None, str, bytes]:
    req = Request(url, headers={"User-Agent": "HydraMind-VerifyAssist/1.0 (research-prototype)"})
    try:
        with urlopen(req, timeout=timeout) as resp:
            ctype = str(resp.headers.get("Content-Type", "")).lower()
            return int(getattr(resp, "status", 200)), ctype, resp.read()
    except HTTPError as exc:
        return int(exc.code), "", b""
    except (URLError, OSError, ValueError):
        return None, "", b""


def _clip_quote(text: str, start_idx: int, max_words: int = 25) -> str:
    left = max(0, start_idx - 80)
    right = min(len(text), start_idx + 180)
    snippet = text[left:right].strip()
    words = snippet.split()
    if len(words) > max_words:
        words = words[:max_words]
    return " ".join(words)


def _date_patterns(date_str: str) -> list[str]:
    patterns = [date_str]
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        patterns.extend([
            dt.strftime("%d %B %Y"),
            dt.strftime("%B %d, %Y"),
            dt.strftime("%d %b %Y"),
            dt.strftime("%d/%m/%Y"),
            dt.strftime("%d-%m-%Y"),
            dt.strftime("%d.%m.%Y"),
            f"{dt.day} {dt.strftime('%B')} {dt.year}",
            f"{dt.day} {dt.strftime('%b')} {dt.year}",
        ])
    except ValueError:
        pass
    return [p.lower() for p in patterns if p]


def evaluate_text_against_row(text: str, row: dict[str, str], is_unreadable: bool = False) -> dict[str, str]:
    if is_unreadable or not text.strip():
        return {
            "evidence_quote": "",
            "page_mentions_place": "n",
            "page_mentions_date": "n",
            "suggested_verdict": "manual_check",
        }

    text_lower = text.lower()
    district = str(row.get("district", "")).strip()
    date_str = str(row.get("date", "")).strip()
    year = date_str[:4] if len(date_str) >= 4 else ""

    place_terms = [district.lower()] if district else []
    if district.lower() == "nilgiris":
        place_terms.extend(["nilgiri", "ooty", "udhagamandalam", "coonoor", "gudalur", "kotagiri"])

    place_idx = -1
    for term in place_terms:
        idx = text_lower.find(term)
        if idx != -1:
            place_idx = idx
            break
    mentions_place = place_idx != -1

    date_idx = -1
    for pat in _date_patterns(date_str):
        idx = text_lower.find(pat)
        if idx != -1:
            date_idx = idx
            break
    mentions_exact_date = date_idx != -1
    year_idx = text_lower.find(year) if year else -1
    mentions_year = year_idx != -1

    # Check if place and exact date appear in the same passage (within 350 chars)
    same_passage = False
    if mentions_place and mentions_exact_date:
        for term in place_terms:
            for m_p in re.finditer(re.escape(term), text_lower):
                for pat in _date_patterns(date_str):
                    for m_d in re.finditer(re.escape(pat), text_lower):
                        if abs(m_p.start() - m_d.start()) <= 350:
                            same_passage = True
                            place_idx = min(m_p.start(), m_d.start())
                            break
                    if same_passage:
                        break
                if same_passage:
                    break

    if same_passage:
        quote = _clip_quote(text, place_idx, max_words=25)
        verdict = "yes" if quote else "manual_check"
    elif mentions_place or mentions_year:
        anchor = place_idx if mentions_place else year_idx
        quote = _clip_quote(text, anchor, max_words=25)
        verdict = "partial"
    else:
        quote = _clip_quote(text, 0, max_words=25)
        verdict = "no"

    return {
        "evidence_quote": quote,
        "page_mentions_place": "y" if mentions_place else "n",
        "page_mentions_date": "y" if mentions_exact_date else "n",
        "suggested_verdict": verdict,
    }


def build_verification_queue(
    events_csv: Path = EVENTS_CSV,
    audit_csv: Path = AUDIT_CSV,
) -> list[dict[str, str]]:
    audit_map: dict[str, str] = {}
    if audit_csv.exists():
        with audit_csv.open("r", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                audit_map[r["event_id"]] = r.get("audit_status", "")

    queued: list[dict[str, str]] = []
    with events_csv.open("r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if str(r.get("is_example", "")).strip().lower() == "true":
                continue
            if str(r.get("verified", "")).strip().lower() == "yes":
                continue
            queued.append({
                "event_id": r["event_id"],
                "date": r["date"],
                "district": r.get("district", ""),
                "hazard": r.get("hazard", ""),
                "location_precision": r.get("location_precision", ""),
                "source_url": r.get("source_url", ""),
                "audit_status": audit_map.get(r["event_id"], ""),
                "evidence_quote": "",
                "page_mentions_place": "",
                "page_mentions_date": "",
                "suggested_verdict": "",
                "reviewer_decision": "",
                "reviewer_notes": "",
            })

    queued.sort(key=lambda x: (urlparse(x["source_url"]).netloc.lower(), x["date"], x["event_id"]))
    return queued


def run_verify_assist(
    events_csv: Path = EVENTS_CSV,
    audit_csv: Path = AUDIT_CSV,
    out_csv: Path = QUEUE_CSV,
    cache_dir: Path = CACHE_DIR,
    fetcher: Callable[[str], tuple[int | None, str, bytes]] = default_fetcher,
    rate_limit_sec: float = 1.0,
) -> dict:
    rows = build_verification_queue(events_csv=events_csv, audit_csv=audit_csv)
    cache_dir.mkdir(parents=True, exist_ok=True)
    last_fetch = 0.0

    for row in rows:
        url = row["source_url"].strip()
        cache_key = hashlib.sha256(url.encode("utf-8")).hexdigest()
        txt_cache = cache_dir / f"{cache_key}.txt"
        meta_cache = cache_dir / f"{cache_key}.status"

        if txt_cache.exists() and meta_cache.exists():
            status_str = meta_cache.read_text(encoding="utf-8").strip()
            text = txt_cache.read_text(encoding="utf-8", errors="replace")
            unreadable = status_str != "ok"
        else:
            if rate_limit_sec > 0 and last_fetch > 0:
                elapsed = time.monotonic() - last_fetch
                if elapsed < rate_limit_sec:
                    time.sleep(rate_limit_sec - elapsed)
            code, ctype, raw = fetcher(url)
            last_fetch = time.monotonic()
            if code is None or code >= 400 or not raw:
                text = ""
                unreadable = True
                meta_cache.write_text(f"unreachable:{code}", encoding="utf-8")
            elif "pdf" in ctype or url.lower().endswith(".pdf"):
                text = extract_pdf_text(raw)
                unreadable = not bool(text.strip())
                meta_cache.write_text("ok" if not unreadable else "pdf_no_text", encoding="utf-8")
            else:
                text = extract_html_text(raw.decode("utf-8", errors="replace"))
                unreadable = not bool(text.strip())
                meta_cache.write_text("ok" if not unreadable else "empty", encoding="utf-8")
            txt_cache.write_text(text, encoding="utf-8")

        res = evaluate_text_against_row(text, row, is_unreadable=unreadable)
        row.update(res)

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=QUEUE_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    verdict_counts = dict(Counter(r["suggested_verdict"] for r in rows))
    domain_counts = dict(Counter(urlparse(r["source_url"]).netloc.lower() for r in rows))
    manual_urls = sorted({r["source_url"] for r in rows if r["suggested_verdict"] == "manual_check"})
    return {
        "total_queued": len(rows),
        "verdict_counts": verdict_counts,
        "domain_counts": domain_counts,
        "manual_check_urls": manual_urls,
    }


if __name__ == "__main__":
    summary = run_verify_assist()
    print("Queued rows:", summary["total_queued"])
    print("Verdict counts:", summary["verdict_counts"])
    print("Domain counts:", summary["domain_counts"])
    print("Manual check URLs:", summary["manual_check_urls"])

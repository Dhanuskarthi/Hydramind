#!/usr/bin/env python3
"""Match GSI-* rows in ml_models/labels/events_real.csv against official GSI exports in ml_models/data/gsi_official/."""
from __future__ import annotations

import csv
import math
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
LABELS_DIR = REPO_ROOT / "ml_models" / "labels"
EVENTS_CSV = LABELS_DIR / "events_real.csv"
REPORT_CSV = LABELS_DIR / "gsi_match_report.csv"
OFFICIAL_DIR = REPO_ROOT / "ml_models" / "data" / "gsi_official"
OFFICIAL_PORTAL_URL = "https://bhusanket.gsi.gov.in/"


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def parse_gsi_history(raw_val: object, slide_no: str = "") -> tuple[str | None, str, int | None]:
    """Parse HISTORY without inventing month/day. Returns (YYYY-MM-DD | None, 'day'|'year'|'none', year)."""
    if raw_val is not None and not (isinstance(raw_val, float) and math.isnan(raw_val)):
        if isinstance(raw_val, (datetime, pd.Timestamp)):
            dt = raw_val.to_pydatetime() if hasattr(raw_val, "to_pydatetime") else raw_val
            return dt.strftime("%Y-%m-%d"), "day", dt.year

        s = str(raw_val).strip()
        if s and s.lower() != "nan":
            # Excel serial date (e.g., 45444)
            if re.fullmatch(r"\d{4,5}(?:\.0+)?", s):
                serial = int(float(s))
                if 20000 <= serial <= 65000:
                    dt = datetime(1899, 12, 30) + timedelta(days=serial)
                    return dt.strftime("%Y-%m-%d"), "day", dt.year

            # Clean ordinal suffixes ("8th August 2019, 15.00 hrs.") -> "8 August 2019"
            cleaned = re.sub(r"(\d+)(st|nd|rd|th)\b", r"\1", s, flags=re.IGNORECASE)
            cleaned = re.sub(r",?\s*\d{1,2}[.:]\d{2}\s*hrs\.?", "", cleaned, flags=re.IGNORECASE).strip()
            for fmt in (
                "%Y-%m-%d",
                "%d-%m-%Y",
                "%d/%m/%Y",
                "%d.%m.%Y",
                "%d %B %Y",
                "%d %b %Y",
                "%B %d, %Y",
                "%b %d, %Y",
            ):
                try:
                    dt = datetime.strptime(cleaned, fmt)
                    return dt.strftime("%Y-%m-%d"), "day", dt.year
                except ValueError:
                    continue

            m_yr = re.search(r"\b(19\d{2}|20[0-2]\d)\b", s)
            if m_yr:
                yr = int(m_yr.group(1))
                return f"{yr}-01-01", "year", yr

    # Fallback: year in SLIDE NO (e.g. TN/NIL/2009/0009 or KER/WYN/58A2/2019/59)
    m_slide = re.search(r"/(19\d{2}|20[0-2]\d)/", str(slide_no))
    if m_slide:
        yr = int(m_slide.group(1))
        return f"{yr}-01-01", "year", yr

    return None, "none", None


def load_official_exports(official_dir: Path = OFFICIAL_DIR) -> pd.DataFrame:
    frames = []
    for path in sorted(official_dir.glob("*.xlsx")):
        df = pd.read_excel(path, skiprows=4)
        df = df.dropna(subset=["LATITUDE", "LONGITUDE"]).copy()
        df["SLIDE NO"] = df["SLIDE NO"].astype(str).str.strip()
        frames.append(df)
    if not frames:
        return pd.DataFrame()
    out = pd.concat(frames, ignore_index=True)
    parsed = [parse_gsi_history(r.get("HISTORY"), str(r.get("SLIDE NO", ""))) for _, r in out.iterrows()]
    out["_parsed_date"] = [p[0] for p in parsed]
    out["_date_precision"] = [p[1] for p in parsed]
    out["_parsed_year"] = [p[2] for p in parsed]
    return out


def match_and_update(
    events_csv: Path = EVENTS_CSV,
    report_csv: Path = REPORT_CSV,
    official_dir: Path = OFFICIAL_DIR,
    today_str: str | None = None,
) -> dict:
    export_df = load_official_exports(official_dir)
    if export_df.empty:
        raise RuntimeError(f"No official exports found in {official_dir}")

    access_today = today_str or date.today().isoformat()
    with events_csv.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = list(reader.fieldnames or [])
        rows = list(reader)

    if "date_precision" not in fieldnames:
        date_idx = fieldnames.index("date") + 1 if "date" in fieldnames else len(fieldnames)
        fieldnames.insert(date_idx, "date_precision")

    report_rows: list[dict[str, str]] = []
    counts = {"matched": 0, "unmatched": 0, "conflict": 0, "day_precision": 0}

    for row in rows:
        if not row.get("date_precision"):
            row["date_precision"] = "day" if not row["event_id"].startswith("GSI-") else "year"

        if not row["event_id"].startswith("GSI-"):
            continue

        eid = row["event_id"]
        lat = float(row["lat"])
        lon = float(row["lon"])
        expected_year = int(row["date"][:4])
        m_inv = re.search(r"\b([A-Z]{2,3}/[A-Z0-9]+(?:/[A-Z0-9]+)+)\b", row.get("evidence_note", ""))
        inv_id = m_inv.group(1).strip() if m_inv else ""

        match_method = "none"
        export_id = ""
        dist_m_str = ""
        year_ok_str = "false"
        raw_hist_str = ""
        status = "unmatched"
        chosen = None

        # (a) Match by inventory ID
        if inv_id:
            id_hits = export_df[export_df["SLIDE NO"].str.upper() == inv_id.upper()]
            if len(id_hits) == 1:
                chosen = id_hits.iloc[0]
                match_method = "id"
            elif len(id_hits) > 1:
                status = "conflict"
                match_method = "id"
                export_id = inv_id

        # (b) Otherwise nearest export point within 500 m with the same year
        if chosen is None and status != "conflict":
            same_yr = export_df[export_df["_parsed_year"] == expected_year].copy()
            if len(same_yr) > 0:
                dists = [
                    haversine_m(lat, lon, float(r["LATITUDE"]), float(r["LONGITUDE"]))
                    for _, r in same_yr.iterrows()
                ]
                same_yr["_dist_m"] = dists
                within = same_yr[same_yr["_dist_m"] <= 500.0].sort_values("_dist_m")
                if len(within) >= 1:
                    chosen = within.iloc[0]
                    match_method = "coords"

        if chosen is not None:
            export_id = str(chosen["SLIDE NO"])
            d_m = haversine_m(lat, lon, float(chosen["LATITUDE"]), float(chosen["LONGITUDE"]))
            dist_m_str = f"{d_m:.1f}"
            p_yr = chosen["_parsed_year"]
            year_ok = (p_yr is None) or (int(p_yr) == expected_year)
            year_ok_str = "true" if year_ok else "false"
            raw_val = chosen.get("HISTORY", "")
            raw_hist_str = "" if pd.isna(raw_val) else str(raw_val).strip()

            if not year_ok:
                status = "conflict"
            else:
                status = "matched"
                row["source_name"] = "GSI Bhukosh landslide inventory (official export)"
                row["source_url"] = OFFICIAL_PORTAL_URL
                row["access_date"] = access_today
                prec = str(chosen["_date_precision"])
                p_date = chosen["_parsed_date"]
                if prec == "day" and p_date:
                    row["date"] = str(p_date)
                    row["date_precision"] = "day"
                    counts["day_precision"] += 1
                else:
                    row["date"] = f"{expected_year}-01-01"
                    row["date_precision"] = "year"

        counts[status] += 1
        report_rows.append({
            "event_id": eid,
            "match_method": match_method,
            "export_id": export_id,
            "distance_m": dist_m_str,
            "year_ok": year_ok_str,
            "official_date_raw": raw_hist_str,
            "status": status,
        })

    with report_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "event_id",
                "match_method",
                "export_id",
                "distance_m",
                "year_ok",
                "official_date_raw",
                "status",
            ],
        )
        writer.writeheader()
        writer.writerows(report_rows)

    with events_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return counts


if __name__ == "__main__":
    summary = match_and_update()
    print("GSI match summary:", summary)

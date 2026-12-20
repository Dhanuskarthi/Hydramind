#!/usr/bin/env python3
"""Validate real disaster label CSVs under ml_models/labels/."""
from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

import pandas as pd

LABELS_DIR = Path(__file__).resolve().parent / "labels"
STUDY_BBOX = (8.0, 14.0, 74.5, 81.5)  # (min_lat, max_lat, min_lon, max_lon)

REQUIRED_COLUMNS = [
    "event_id",
    "date",
    "lat",
    "lon",
    "location_precision",
    "hazard",
    "source_name",
    "source_url",
    "access_date",
    "verified",
    "evidence_note",
]
ALLOWED_PRECISION = {"point", "village", "taluk", "district"}
ALLOWED_HAZARD = {"flood", "landslide"}
ALLOWED_VERIFIED = {"yes", "partial", "no"}


def _is_true_flag(val: object) -> bool:
    return str(val).strip().lower() in {"true", "1", "yes"}


def validate_labels_df(
    df: pd.DataFrame,
    today: date | None = None,
    bbox: tuple[float, float, float, float] = STUDY_BBOX,
) -> tuple[list[str], pd.DataFrame]:
    """Validate label DataFrame. Returns (errors, non_example_df)."""
    errors: list[str] = []
    if today is None:
        today = date.today()

    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        errors.append(f"Missing required columns: {missing_cols}")
        return errors, df.iloc[0:0].copy()

    if len(df) == 0:
        return errors, df.copy()

    seen_ids: set[str] = set()
    min_lat, max_lat, min_lon, max_lon = bbox

    for idx, row in df.iterrows():
        row_num = int(idx) + 2
        ev_id = str(row.get("event_id", "")).strip()
        if not ev_id or ev_id.lower() == "nan":
            errors.append(f"Row {row_num}: missing event_id")
        elif ev_id in seen_ids:
            errors.append(f"Row {row_num}: duplicate event_id '{ev_id}'")
        seen_ids.add(ev_id)

        url = str(row.get("source_url", "")).strip()
        if not url or url.lower() == "nan" or not re.match(r"^https?://\S+", url):
            errors.append(f"Row {row_num} ({ev_id}): missing or invalid source_url '{url}'")

        date_str = str(row.get("date", "")).strip()
        try:
            parsed_dt = date.fromisoformat(date_str)
            if parsed_dt > today:
                errors.append(f"Row {row_num} ({ev_id}): future date '{date_str}' > {today.isoformat()}")
        except ValueError:
            errors.append(f"Row {row_num} ({ev_id}): invalid YYYY-MM-DD date '{date_str}'")

        try:
            lat = float(row.get("lat"))
            lon = float(row.get("lon"))
            if not (min_lat <= lat <= max_lat and min_lon <= lon <= max_lon):
                errors.append(
                    f"Row {row_num} ({ev_id}): coordinates ({lat}, {lon}) outside study bbox {bbox}"
                )
        except (TypeError, ValueError):
            errors.append(f"Row {row_num} ({ev_id}): non-numeric lat/lon")

        prec = str(row.get("location_precision", "")).strip().lower()
        if prec not in ALLOWED_PRECISION:
            errors.append(f"Row {row_num} ({ev_id}): invalid location_precision '{prec}'")

        haz = str(row.get("hazard", "")).strip().lower()
        if haz not in ALLOWED_HAZARD:
            errors.append(f"Row {row_num} ({ev_id}): invalid hazard '{haz}'")

        ver = str(row.get("verified", "")).strip().lower()
        if ver not in ALLOWED_VERIFIED:
            errors.append(f"Row {row_num} ({ev_id}): invalid verified '{ver}'")

    if "is_example" in df.columns:
        non_example = df[~df["is_example"].apply(_is_true_flag)].copy()
    else:
        non_example = df.copy()
    return errors, non_example


def load_label_files(labels_dir: Path = LABELS_DIR, today: date | None = None) -> tuple[list[str], pd.DataFrame]:
    """Load and validate all CSVs in labels_dir (excluding labels_template.csv)."""
    if not labels_dir.exists():
        return [], pd.DataFrame(columns=REQUIRED_COLUMNS)

    frames = []
    for p in sorted(labels_dir.glob("*.csv")):
        if p.name in {
            "labels_template.csv",
            "audit_report.csv",
            "verification_queue.csv",
            "events_real.backup.csv",
            "ml_labels_changes.csv",
            "gsi_match_report.csv",
        }:
            continue
        df_part = pd.read_csv(p)
        if len(df_part) > 0:
            frames.append(df_part)

    if not frames:
        return [], pd.DataFrame(columns=REQUIRED_COLUMNS)

    combined = pd.concat(frames, ignore_index=True)
    return validate_labels_df(combined, today=today)


def print_summary(non_example_df: pd.DataFrame) -> None:
    verified_yes = (
        non_example_df[non_example_df["verified"].astype(str).str.lower() == "yes"]
        if len(non_example_df)
        else non_example_df
    )
    print(f"Non-example rows: {len(non_example_df)} | Verified (yes): {len(verified_yes)}")
    if len(non_example_df) > 0:
        ver_counts = non_example_df["verified"].astype(str).str.lower().value_counts().to_dict()
        prec_counts = non_example_df["location_precision"].astype(str).str.lower().value_counts().to_dict()
        print("By verified status:", ver_counts)
        print("By location_precision:", prec_counts)
    if len(verified_yes) == 0:
        print("Counts by year/hazard/district: (none)")
        return
    tmp = verified_yes.copy()
    tmp["year"] = tmp["date"].astype(str).str.slice(0, 4)
    if "district" not in tmp.columns:
        tmp["district"] = "Unknown"
    grouped = tmp.groupby(["year", "hazard", "district"]).size().reset_index(name="count")
    print("Verified counts by year / hazard / district:")
    for _, r in grouped.iterrows():
        print(f"  {r['year']} | {r['hazard']} | {r['district']}: {r['count']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate HydraMind real event labels")
    parser.add_argument("--dir", type=Path, default=LABELS_DIR, help="Path to labels directory")
    args = parser.parse_args()

    errors, non_example = load_label_files(args.dir)
    if errors:
        print("VALIDATION FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("VALIDATION PASSED (example rows excluded from counts).")
    print_summary(non_example)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

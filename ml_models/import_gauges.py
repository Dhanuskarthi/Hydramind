#!/usr/bin/env python3
"""Optional CWC / India-WRIS river gauge CSV importer and validator."""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

GAUGES_DIR = Path(__file__).resolve().parent / "data" / "gauges"
REQUIRED_COLS = ["station_id", "date", "lat", "lon", "discharge_m3s", "water_level_m", "source_url"]


def validate_gauge_df(df: pd.DataFrame) -> list[str]:
    errors: list[str] = []
    missing = [c for c in REQUIRED_COLS if c not in df.columns]
    if missing:
        return [f"Missing columns: {missing}"]
    for i, r in df.iterrows():
        if not str(r.get("source_url", "")).startswith(("http://", "https://")):
            errors.append(f"Row {i + 2}: missing source_url")
        if float(r.get("discharge_m3s", -1)) < 0:
            errors.append(f"Row {i + 2}: negative discharge_m3s")
    return errors


def load_gauges(gauges_dir: Path = GAUGES_DIR) -> dict:
    files = sorted(gauges_dir.glob("*.csv")) if gauges_dir.exists() else []
    if not files:
        return {"status": "skipped", "reason": "No CWC/India-WRIS gauge CSV files in ml_models/data/gauges/."}
    frames = [pd.read_csv(f) for f in files]
    combined = pd.concat(frames, ignore_index=True)
    errs = validate_gauge_df(combined)
    if errs:
        return {"status": "error", "errors": errs}
    return {"status": "ok", "rows": len(combined), "stations": int(combined["station_id"].nunique())}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", type=Path, default=GAUGES_DIR)
    args = parser.parse_args()
    print(load_gauges(args.dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

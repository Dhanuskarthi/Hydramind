#!/usr/bin/env python3
"""Compare Open-Meteo rainfall against an optional second gridded rainfall CSV."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def compare_providers(
    openmeteo_csv: Path,
    secondary_csv: Path | None = None,
    heavy_thresh_mm: float = 64.5,
) -> dict:
    if secondary_csv is None or not secondary_csv.exists():
        return {"status": "planned_test", "reason": "No second rainfall provider CSV present."}

    om = pd.read_csv(openmeteo_csv)
    sec = pd.read_csv(secondary_csv)
    merged = om.merge(sec, on=["Date"], suffixes=("_om", "_sec"))
    if len(merged) == 0:
        return {"status": "empty_overlap", "n": 0}

    diff = merged["Rainfall_mm_24hr"] - merged["rain_mm"]
    missed_om = ((merged["rain_mm"] >= heavy_thresh_mm) & (merged["Rainfall_mm_24hr"] < heavy_thresh_mm)).mean()
    return {
        "status": "ok",
        "n": int(len(merged)),
        "mean_bias_mm": float(np.mean(diff)),
        "missed_heavy_rate": float(missed_om),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--openmeteo", type=Path, default=Path("ml_models/data/openmeteo_nilgiris_2018_2025.csv"))
    parser.add_argument("--secondary", type=Path, default=None)
    args = parser.parse_args()
    res = compare_providers(args.openmeteo, args.secondary)
    print(res)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

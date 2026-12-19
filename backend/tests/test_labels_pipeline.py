"""Tests for Round 8 Phase 1 real-label schema, validator, <5 positives guard, and example exclusion."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "ml_models"))

from evaluate_and_train import (  # noqa: E402
    build_matched_real_dataset,
    compute_past_only_rolling_rain,
    evaluate_real_split,
)
from validate_labels import LABELS_DIR, load_label_files, validate_labels_df  # noqa: E402


def _valid_row(**overrides):
    row = {
        "event_id": "EV-001",
        "date": "2023-11-23",
        "lat": 11.3530,
        "lon": 76.7959,
        "district": "Nilgiris",
        "location_precision": "taluk",
        "hazard": "landslide",
        "source_name": "Telangana Today",
        "source_url": "https://telanganatoday.com/example",
        "access_date": "2026-12-07",
        "verified": "yes",
        "evidence_note": "Coonoor landslide",
        "is_example": False,
    }
    row.update(overrides)
    return row


def test_validator_rejects_bad_rows():
    today = date(2026, 12, 19)
    bad_df = pd.DataFrame([
        _valid_row(event_id="BAD-URL", source_url=""),
        _valid_row(event_id="BAD-COORD", lat=55.0, lon=0.0),
        _valid_row(event_id="DUP-1"),
        _valid_row(event_id="DUP-1"),
        _valid_row(event_id="FUTURE", date="2099-01-01"),
    ])
    errors, _ = validate_labels_df(bad_df, today=today)
    joined = "\n".join(errors)
    assert "source_url" in joined
    assert "outside study bbox" in joined
    assert "duplicate event_id" in joined
    assert "future date" in joined


def test_example_rows_excluded_from_evaluation(tmp_path: Path):
    import shutil

    shutil.copy(LABELS_DIR / "labels_example.csv", tmp_path / "labels_example.csv")
    errors, non_ex = load_label_files(tmp_path)
    assert errors == []
    assert len(non_ex) == 0

    real_errors, _ = load_label_files(LABELS_DIR)
    assert real_errors == []

    om = pd.DataFrame([
        {"Station_ID": "RS01", "Date": "2019-08-09", "Lat": 11.4064, "Lon": 76.6932, "Rainfall_mm_24hr": 10.0},
        {"Station_ID": "RS01", "Date": "2019-09-01", "Lat": 11.4064, "Lon": 76.6932, "Rainfall_mm_24hr": 2.0},
    ])
    ex_df = pd.read_csv(LABELS_DIR / "labels_example.csv")
    matched = build_matched_real_dataset(om, ex_df)
    assert len(matched) == 0


def test_past_only_rolling_rain_has_no_day_t_leakage():
    df = pd.DataFrame([
        {"Station_ID": "S1", "Date_str": "2023-11-21", "Rainfall_mm_24hr": 10.0},
        {"Station_ID": "S1", "Date_str": "2023-11-22", "Rainfall_mm_24hr": 20.0},
        {"Station_ID": "S1", "Date_str": "2023-11-23", "Rainfall_mm_24hr": 999.0},
    ])
    out = compute_past_only_rolling_rain(df)
    # Day 2023-11-23 must only sum 2023-11-21 (10) + 2023-11-22 (20) = 30, never including 999.0
    assert out.iloc[2]["Past_3day_mm"] == 30.0


def test_min_five_positives_guard_behaves():
    y_few = np.array([1, 1, 1, 1, 0, 0, 0, 0])
    p_few = np.array([0.9, 0.8, 0.7, 0.6, 0.1, 0.2, 0.1, 0.2])
    assert evaluate_real_split(y_few, p_few, min_positives=5) is None

    y_ok = np.array([1, 1, 1, 1, 1, 0, 0, 0, 0, 0])
    p_ok = np.array([0.9, 0.85, 0.8, 0.75, 0.7, 0.1, 0.15, 0.2, 0.25, 0.3])
    res = evaluate_real_split(y_ok, p_ok, min_positives=5)
    assert res is not None
    assert "f1_ci" in res and "brier" in res

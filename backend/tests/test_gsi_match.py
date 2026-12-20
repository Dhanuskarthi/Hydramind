"""Tests for scripts/match_gsi_official.py and date_precision=year evaluation guard."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "ml_models"))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from evaluate_and_train import build_matched_real_dataset  # noqa: E402
from match_gsi_official import parse_gsi_history  # noqa: E402


def test_parse_gsi_history_never_invents_month_or_day():
    d_day, p_day, y_day = parse_gsi_history("8th August 2019, 15.00 hrs.", "KER/WYN/58A2/2019/59")
    assert (d_day, p_day, y_day) == ("2019-08-08", "day", 2019)

    d_yr, p_yr, y_yr = parse_gsi_history("2018", "TN/NIL/58A11/2018/01")
    assert (d_yr, p_yr, y_yr) == ("2018-01-01", "year", 2018)

    d_fb, p_fb, y_fb = parse_gsi_history(float("nan"), "TN/NIL/2009/0009")
    assert (d_fb, p_fb, y_fb) == ("2009-01-01", "year", 2009)


def test_no_year_precision_row_in_daily_evaluation_set():
    om = pd.DataFrame([
        {
            "Station_ID": "RS01",
            "Date": "2019-01-01",
            "Lat": 11.4064,
            "Lon": 76.6932,
            "Rainfall_mm_24hr": 5.0,
            "Soil_Moisture_avg": 30.0,
        },
        {
            "Station_ID": "RS01",
            "Date": "2019-08-09",
            "Lat": 11.4064,
            "Lon": 76.6932,
            "Rainfall_mm_24hr": 10.0,
            "Soil_Moisture_avg": 45.0,
        },
        {
            "Station_ID": "RS01",
            "Date": "2019-09-10",
            "Lat": 11.4064,
            "Lon": 76.6932,
            "Rainfall_mm_24hr": 2.0,
            "Soil_Moisture_avg": 25.0,
        },
    ])
    labels = pd.DataFrame([
        {
            "event_id": "GSI-YEAR-ONLY",
            "date": "2019-01-01",
            "date_precision": "year",
            "lat": 11.4064,
            "lon": 76.6932,
            "verified": "yes",
            "is_example": "false",
        },
        {
            "event_id": "REAL-DAY",
            "date": "2019-08-09",
            "date_precision": "day",
            "lat": 11.4064,
            "lon": 76.6932,
            "verified": "yes",
            "is_example": "false",
        },
    ])
    matched = build_matched_real_dataset(om, labels, neg_same_loc=1)
    pos_dates = set(matched.loc[matched["label"] == 1, "Date_str"].astype(str))
    assert pos_dates == {"2019-08-09"}
    assert "2019-01-01" not in pos_dates

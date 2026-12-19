"""Tests for Round 8 Phase 4 pluggable rainfall/gauge providers and /health reporting."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "ml_models"))

from compare_rainfall_providers import compare_providers  # noqa: E402
from import_gauges import load_gauges, validate_gauge_df  # noqa: E402

from app.main import app  # noqa: E402
from app.services.rainfall_provider import (  # noqa: E402
    NotConfiguredError,
    OpenMeteoRainfallProvider,
    SecondaryGriddedProvider,
)


def test_openmeteo_active_and_secondary_stub_not_configured():
    om = OpenMeteoRainfallProvider()
    assert om.status()["status"] == "active"

    stub = SecondaryGriddedProvider(data_dir="")
    assert stub.status()["status"] == "not_configured"
    with pytest.raises(NotConfiguredError):
        stub.get_daily_rain(11.4, 76.7, "2023-11-23")


def test_compare_providers_reports_planned_when_missing(tmp_path: Path):
    res = compare_providers(tmp_path / "om.csv", None)
    assert res["status"] == "planned_test"


def test_gauge_importer_skips_empty_and_validates(tmp_path: Path):
    assert load_gauges(tmp_path)["status"] == "skipped"
    bad = pd.DataFrame([{
        "station_id": "G1", "date": "2024-01-01", "lat": 11.4, "lon": 76.7,
        "discharge_m3s": -5.0, "water_level_m": 1.0, "source_url": "",
    }])
    errs = validate_gauge_df(bad)
    assert len(errs) == 2


def test_health_includes_data_providers():
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    dp = res.json()["data_providers"]
    assert dp["open_meteo"]["status"] == "active"
    assert dp["imd_or_gpm_imerg"]["status"] == "not_configured"

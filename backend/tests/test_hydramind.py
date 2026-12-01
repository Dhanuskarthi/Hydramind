"""
Unit & contract tests for HydraMind backend.
Covers schemas, risk thresholds, grid creation + disk cache, model loading,
/health, /model-status, /predict/custom boundaries, alerts auth/rate-limit,
and OSM non-Nilgiris failure behavior.
"""
from __future__ import annotations

import pandas as pd
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from starlette.requests import Request

from app.ai.features import FEATURE_COLUMNS
from app.ai.lstm_forecaster import LSTMForecaster
from app.ai.unet_segmentor import UNetSegmentor
from app.ai.xgboost_predictor import XGBoostPredictor
from app.config import settings
from app.main import health
from app.routers import alerts, historical, predict
from app.services.osm_service import OSMService
from app.utils.grid import create_grid
from app.utils.grid_cache import load_static_grid, save_static_grid


def _run_sync_coro(coro):
    """Drive an async endpoint coroutine without external event loop hangs."""
    try:
        coro.send(None)
    except StopIteration as exc:
        return exc.value
    raise AssertionError("Coroutine yielded unexpectedly")


def test_risk_thresholds_ordered():
    t = settings.RISK_THRESHOLDS
    assert t["MINIMAL"] < t["LOW"] < t["MEDIUM"] < t["HIGH"] < t["CRITICAL"]
    assert t["CRITICAL"] == 0.85


def test_create_grid_respects_max_cells():
    # Large bounding box that would exceed 1600 cells at 150m
    bounds = (76.50, 11.20, 77.00, 11.60)
    grid = create_grid(bounds, cell_size_m=150, max_cells=400)
    assert not grid.empty
    assert len(grid) <= 450
    assert "grid_id" in grid.columns


def test_grid_cache_roundtrip(tmp_path):
    bounds = (76.60, 11.35, 76.70, 11.45)
    grid = create_grid(bounds, cell_size_m=1500, max_cells=50)
    grid["elevation_m"] = 1400.0
    saved = save_static_grid("Test Nilgiris", grid, bounds, cache_dir=tmp_path)
    assert saved is not None and saved.exists()

    loaded = load_static_grid("Test Nilgiris", cache_dir=tmp_path)
    assert loaded is not None
    loaded_grid, loaded_bounds = loaded
    assert len(loaded_grid) == len(grid)
    assert loaded_bounds == pytest.approx(bounds)


def test_models_load_and_feature_schema():
    assert len(FEATURE_COLUMNS) == 12
    xgb = XGBoostPredictor()
    lstm = LSTMForecaster()
    unet = UNetSegmentor()

    assert xgb.status == "loaded"
    assert lstm.status == "loaded"
    assert unet.status in ("loaded", "fallback")

    row = pd.DataFrame([{col: 10.0 for col in FEATURE_COLUMNS}])[FEATURE_COLUMNS]
    proba = xgb.predict_proba(row)
    assert proba.shape == (1,)
    assert 0.0 <= float(proba[0]) <= 1.0


def test_health_and_model_status():
    h = _run_sync_coro(health())
    assert h == {"status": "ok"}

    ms = _run_sync_coro(predict.get_model_status())
    assert ms["xgboost"] == "loaded"
    assert ms["lstm"] == "loaded"
    assert ms["unet"] in ("loaded", "fallback")


def test_predict_custom_schema_and_boundaries():
    with pytest.raises(ValidationError):
        predict.CustomScenarioRequest(rainfall_24h_mm=-5.0)
    with pytest.raises(ValidationError):
        predict.CustomScenarioRequest(soil_moisture_pct=150.0)

    low_res = _run_sync_coro(
        predict.predict_custom_scenario(
            predict.CustomScenarioRequest(
                rainfall_24h_mm=0.0,
                soil_moisture_pct=10.0,
                elevation_m=2400.0,
                slope_deg=5.0,
                dist_to_river_m=3000.0,
                urban_density_pct=5.0,
            )
        )
    )
    high_res = _run_sync_coro(
        predict.predict_custom_scenario(
            predict.CustomScenarioRequest(
                rainfall_24h_mm=300.0,
                soil_moisture_pct=95.0,
                elevation_m=350.0,
                slope_deg=35.0,
                dist_to_river_m=30.0,
                urban_density_pct=80.0,
            )
        )
    )
    assert low_res["source"] == "xgboost"
    assert high_res["flood_probability"] > low_res["flood_probability"]
    assert "indicative estimate" in low_res["indicative_estimate_note"]


def test_alerts_auth_and_rate_limit():
    alerts._ALERTS.clear()
    alerts._REQUEST_TIMESTAMPS.clear()
    settings.ALERT_API_KEY = "ci-test-key"
    req = Request({"type": "http", "client": ("10.0.0.1", 5000), "headers": []})

    with pytest.raises(HTTPException) as bad_auth:
        _run_sync_coro(
            alerts.draft_alert(
                alerts.AlertDraftRequest(village="Coonoor", message="Heavy rain advisory"),
                req,
                x_api_key="wrong",
            )
        )
    assert bad_auth.value.status_code == 401

    for i in range(5):
        out = _run_sync_coro(
            alerts.draft_alert(
                alerts.AlertDraftRequest(village="Coonoor", message=f"Draft alert #{i+1}"),
                req,
                x_api_key="ci-test-key",
            )
        )
        assert out["status"] == "drafted"

    with pytest.raises(HTTPException) as limited:
        _run_sync_coro(
            alerts.draft_alert(
                alerts.AlertDraftRequest(village="Coonoor", message="Over limit"),
                req,
                x_api_key="ci-test-key",
            )
        )
    assert limited.value.status_code == 429


def test_historical_2009_sensor_and_illustrative_flag():
    res = _run_sync_coro(historical.get_historical_satellite_event("nilgiris_2009"))
    ev = res["event"]
    assert "Sentinel-1" not in ev["satellite"]["sensor"]
    assert ev["polygons_type"] == "illustrative"


def test_osm_never_substitutes_other_city(monkeypatch):
    import osmnx as ox

    osm = OSMService()
    monkeypatch.setattr(ox, "geocode_to_gdf", lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("offline")))
    assert osm.fetch_district_data("Madurai, India") is None

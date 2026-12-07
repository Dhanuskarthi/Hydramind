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
    assert h["status"] == "ok"
    assert isinstance(h["frontend_bundle"], bool)
    assert h["storage_mode"] in ("ephemeral", "persistent")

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
                alerts.AlertDraftRequest(village=f"Coonoor-{i+1}", message=f"Draft alert #{i+1}"),
                req,
                x_api_key="ci-test-key",
            )
        )
        assert out["status"] == "draft"
        assert out["deduplicated"] is False

    # Duplicate within 15 min is suppressed (before or after rate limit; test with fresh IP)
    req2 = Request({"type": "http", "client": ("10.0.0.2", 5000), "headers": []})
    d1 = _run_sync_coro(
        alerts.draft_alert(
            alerts.AlertDraftRequest(village="Kallar", message="Heavy rain"),
            req2,
            x_api_key="ci-test-key",
        )
    )
    d2 = _run_sync_coro(
        alerts.draft_alert(
            alerts.AlertDraftRequest(village="Kallar", message="Heavy rain"),
            req2,
            x_api_key="ci-test-key",
        )
    )
    assert d1["deduplicated"] is False
    assert d2["deduplicated"] is True

    # Approve alert lifecycle
    approved = _run_sync_coro(alerts.approve_alert(d1["alert"]["id"], x_api_key="ci-test-key"))
    assert approved["status"] == "approved"
    assert approved["dispatched"] is False

    with pytest.raises(HTTPException) as limited:
        _run_sync_coro(
            alerts.draft_alert(
                alerts.AlertDraftRequest(village="OverLimit", message="Over limit"),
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


def test_bounded_ttl_cache_eviction():
    from app.utils.cache import BoundedTTLCache

    cache = BoundedTTLCache(max_entries=2, ttl_seconds=60)
    cache.set("a", 1)
    cache.set("b", 2)
    cache.set("c", 3)
    assert cache.get("a") is None
    assert cache.get("b") == 2
    assert cache.get("c") == 3


def test_villages_unknown_district_not_faked():
    from app.routers.villages import get_villages

    res = _run_sync_coro(get_villages("UnknownDistrict_999"))
    assert res["data_available"] is False
    assert res["villages"] == []
    assert res["is_demo"] is True


def test_evacuation_route_honesty_flags():
    from app.routers.evacuation import get_evacuation_route

    res = _run_sync_coro(get_evacuation_route(village="Coonoor", lat=11.353, lon=76.7959))
    assert res["is_demo"] is True
    assert res["road_network_checked"] is False
    assert res["flood_road_avoidance"] is False
    assert res["route_safety_status"] == "UNVERIFIED_STRAIGHT_LINE_DEMO"


def test_decision_engine_no_hardcoded_075():
    import geopandas as gpd
    from shapely.geometry import box

    from app.services.decision_engine import DecisionEngine

    de = DecisionEngine()
    gdf = gpd.GeoDataFrame(
        {"grid_id": ["G1", "G2"], "flood_probability": [0.91, 0.30]},
        geometry=[box(0, 0, 1, 1), box(1, 1, 2, 2)],
        crs="EPSG:4326",
    )
    out = de.compute_rescue_priorities(gdf, {"affected_villages": ["Coonoor"]})
    prob = out[0]["flood_probability"]
    val = prob[0] if isinstance(prob, list) else prob
    assert abs(val - 0.91) < 1e-6


def test_risk_engine_confidence_and_missing_data():
    from app.services.risk_engine import RiskEngine

    re_eng = RiskEngine()
    grid = create_grid((76.68, 11.40, 76.70, 11.42), cell_size_m=1000, max_cells=10)
    scored = re_eng.calculate_risk(grid, {"current_rainfall_mm": 0.0, "is_fallback": True}, {"available": False})
    assert "confidence" in scored.columns
    assert "missing_data_fields" in scored.columns
    assert float(scored["confidence"].iloc[0]) < 1.0


def test_river_service_offline_fallback(monkeypatch):
    import aiohttp

    from app.services.river_service import RiverService

    class _FailSession:
        def __init__(self, *a, **kw): pass
        async def __aenter__(self): raise OSError("offline")
        async def __aexit__(self, *a): return False

    monkeypatch.setattr(aiohttp, "ClientSession", _FailSession)
    rs = RiverService()
    res = _run_sync_coro(rs.get_river_discharge(11.4064, 76.6932))
    assert res["available"] is False
    assert res["data_quality"] == "unavailable"
    assert res["is_fallback"] is True


def test_routing_service_fallback_when_offline(monkeypatch):
    import osmnx as ox

    from app.services.routing_service import RoadRoutingService

    monkeypatch.setattr(ox, "graph_from_point", lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("offline")))
    rr = RoadRoutingService()
    out = rr.compute_route(11.3530, 76.7959, 11.3600, 76.8000)
    assert out["road_network_checked"] is False
    assert out["route_safety_status"] == "UNVERIFIED_STRAIGHT_LINE_DEMO"


def test_data_quality_validator():
    from app.services.data_quality import DataQualityValidator

    assert DataQualityValidator.validate_coordinates(11.4, 76.7) == []
    assert len(DataQualityValidator.validate_coordinates(120.0, 200.0)) == 2
    assert DataQualityValidator.detect_duplicates(["2026-01-01T00:00", "2026-01-01T00:00"]) == 1

    rep = DataQualityValidator.validate_rainfall_payload(
        {"current_rainfall_mm": -5.0, "soil_moisture_pct": 110.0}, 11.4, 76.7
    )
    assert rep["valid"] is False
    assert any("outlier_rainfall" in x for x in rep["issues"])


def test_gis_utm_flood_extent_sqkm():
    import geopandas as gpd
    from shapely.geometry import box

    from app.gis.flood_risk_fusion import FloodRiskFusion

    gdf = gpd.GeoDataFrame(geometry=[box(76.69, 11.40, 76.70, 11.41)], crs="EPSG:4326")
    area_sqkm = FloodRiskFusion.compute_flood_extent_sqkm(gdf)
    assert 0.5 < area_sqkm < 2.0


def test_phase_c_calibration_shap_and_confidence():
    xgb = XGBoostPredictor()
    assert xgb.is_calibrated is True
    row = pd.DataFrame([{col: 10.0 for col in FEATURE_COLUMNS}])[FEATURE_COLUMNS]
    drivers = xgb.explain_top_features(row, top_k=3)
    assert len(drivers) == 1
    assert len(drivers[0]) == 3
    assert {"feature", "shap", "value", "direction"}.issubset(drivers[0][0].keys())

    assert xgb.compute_confidence_tag(0.90, data_complete=True) == "HIGH"
    assert xgb.compute_confidence_tag(0.65, data_complete=True) == "MEDIUM"
    assert xgb.compute_confidence_tag(0.52, data_complete=True) == "LOW"
    assert xgb.compute_confidence_tag(0.90, data_complete=False) == "LOW"


def test_phase_c_history_districts_and_alert_workflow(tmp_path):
    from app.services.sqlite_store import get_prediction_history, log_prediction

    db_file = tmp_path / "test_hydramind.sqlite"
    row_id = log_prediction(
        district="The Nilgiris",
        rainfall_mm=42.5,
        soil_moisture_pct=65.0,
        mean_probability=0.41,
        max_probability=0.88,
        p95_probability=0.79,
        total_cells=100,
        critical_cells=4,
        high_cells=12,
        is_fallback=False,
        db_path=db_file,
    )
    assert row_id >= 1
    hist = get_prediction_history(district="The Nilgiris", limit=10, db_path=db_file)
    assert len(hist) == 1
    assert hist[0]["rainfall_mm"] == pytest.approx(42.5)

    dists = _run_sync_coro(predict.list_supported_districts())
    names = {d["canonical_name"] for d in dists["districts"]}
    assert {"The Nilgiris", "Wayanad", "Chennai"}.issubset(names)

    with pytest.raises(HTTPException) as bad_dist:
        predict._resolve_district_meta("Atlantis")
    assert bad_dist.value.status_code == 400

    alerts._ALERTS.clear()
    alerts._REQUEST_TIMESTAMPS.clear()
    settings.ALERT_API_KEY = "ci-test-key"
    req = Request({"type": "http", "client": ("10.0.0.9", 5000), "headers": []})
    draft = _run_sync_coro(
        alerts.draft_alert(
            alerts.AlertDraftRequest(village="Wayanad-1", message="Test alert"),
            req,
            x_api_key="ci-test-key",
        )
    )
    rej = _run_sync_coro(
        alerts.reject_alert(draft["alert"]["id"], reason="false_positive", x_api_key="ci-test-key")
    )
    assert rej["status"] == "rejected"
    audit = _run_sync_coro(alerts.get_alert_audit_log(alert_id=draft["alert"]["id"]))
    assert len(audit["items"]) >= 1


def test_phase_c_security_headers_and_size_limit():
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)
    r = client.get("/health")
    assert r.status_code == 200
    assert r.headers.get("x-content-type-options") == "nosniff"
    assert r.headers.get("x-frame-options") == "DENY"

    r_big = client.post("/api/v1/predict/custom", headers={"Content-Length": str(5 * 1024 * 1024)}, json={})
    assert r_big.status_code == 413


def test_phase_1_ensemble_weights_loaded_and_predict_custom():
    from app.config import load_ensemble_weights

    w_lstm, w_xgb, src = load_ensemble_weights(settings.MODEL_DIR / "ensemble_weights.json")
    assert w_lstm == 0.0
    assert w_xgb == 1.0
    assert src == "validation_selected_synthetic"

    res = _run_sync_coro(
        predict.predict_custom_scenario(
            predict.CustomScenarioRequest(
                rainfall_24h_mm=180.0,
                soil_moisture_pct=85.0,
                elevation_m=1200.0,
                slope_deg=30.0,
                dist_to_river_m=100.0,
                urban_density_pct=45.0,
            )
        )
    )
    assert res["weights_source"] == "validation_selected_synthetic"
    assert res["temporal_trend"]["informational_only"] is True
    assert 0.0 <= res["temporal_trend"]["lstm_probability"] <= 1.0
    assert res["calibration_applied_to"] == "xgboost_only"
    assert res["ensemble_breakdown"]["weights"] == {"lstm": 0.0, "xgboost": 1.0}
    assert res["flood_probability"] == pytest.approx(res["ensemble_breakdown"]["xgboost_spatial_risk"], abs=1e-3)


def test_phase_1_missing_weights_file_fallback(tmp_path, caplog):
    from app.config import load_ensemble_weights

    with caplog.at_level("WARNING"):
        w_lstm, w_xgb, src = load_ensemble_weights(tmp_path / "missing_ensemble_weights.json")
    assert (w_lstm, w_xgb, src) == (0.0, 1.0, "fallback_default")
    assert any("Ensemble weights file not found" in rec.message for rec in caplog.records)

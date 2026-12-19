"""
/api/v1/predict  —  Full multi-model prediction pipeline endpoint
==================================================================
This single endpoint orchestrates the entire AI pipeline:

    1. Open-Meteo       → fetch past 24hr rainfall sequence
    2. LSTMForecaster   → predict next-hour rainfall
    3. OSMService       → fetch hydrology / infra features
    4. DEMService       → fetch terrain (elevation, slope)
    5. SoilService      → soil moisture / permeability
    6. XGBoostPredictor → per-cell flood probability
    7. UNetSegmentor    → flood inundation mask (if satellite image provided)
    8. FloodRiskFusion  → spatial overlay → affected areas
    9. DecisionEngine   → severity, alerts, evacuation routes

The result is a comprehensive GeoJSON + decision payload that the
React dashboard and Flutter app consume directly.
"""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Body, HTTPException, Query
from pydantic import BaseModel, Field

from app.ai.lstm_forecaster import LSTMForecaster
from app.ai.uncertainty import get_probability_interval_details
from app.ai.unet_segmentor import UNetSegmentor
from app.ai.xgboost_predictor import FEATURE_COLUMNS, XGBoostPredictor
from app.config import settings
from app.gis.flood_risk_fusion import FloodRiskFusion
from app.services.decision_engine import DecisionEngine
from app.services.dem_service import DEMService
from app.services.osm_service import OSMService
from app.services.rainfall_service import RainfallService
from app.services.soil_service import SoilService
from app.services.sqlite_store import get_prediction_history, log_prediction
from app.utils.cache import BoundedTTLCache
from app.utils.grid import create_grid
from app.utils.grid_cache import load_static_grid, save_static_grid

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["predict"])

# Supported districts with verified spatial extent & provenance metadata (C5)
SUPPORTED_DISTRICTS: dict[str, dict] = {
    "nilgiris": {
        "canonical_name": "The Nilgiris",
        "state": "Tamil Nadu",
        "bounds": (76.22, 11.15, 77.05, 11.72),
        "provenance": "OpenStreetMap + SRTM 30m DEM + Open-Meteo + SoilGrids",
    },
    "the nilgiris": {
        "canonical_name": "The Nilgiris",
        "state": "Tamil Nadu",
        "bounds": (76.22, 11.15, 77.05, 11.72),
        "provenance": "OpenStreetMap + SRTM 30m DEM + Open-Meteo + SoilGrids",
    },
    "wayanad": {
        "canonical_name": "Wayanad",
        "state": "Kerala",
        "bounds": (75.77, 11.44, 76.44, 11.98),
        "provenance": "OpenStreetMap + SRTM 30m DEM + Open-Meteo + SoilGrids",
    },
    "chennai": {
        "canonical_name": "Chennai",
        "state": "Tamil Nadu",
        "bounds": (80.10, 12.90, 80.35, 13.25),
        "provenance": "OpenStreetMap + SRTM 30m DEM + Open-Meteo + SoilGrids",
    },
}


def _resolve_district_meta(district_name: str) -> dict:
    key = district_name.strip().lower().replace(", india", "").strip()
    if key not in SUPPORTED_DISTRICTS:
        supported = ", ".join(["The Nilgiris", "Wayanad", "Chennai"])
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported district '{district_name}'. "
                f"HydraMind currently supports: {supported}."
            ),
        )
    return SUPPORTED_DISTRICTS[key]


# Bounded TTL-LRU prediction cache for fast responses and low memory footprint
_PREDICT_CACHE = BoundedTTLCache(max_entries=16, ttl_seconds=900)

# Singletons – loaded once at startup
osm_service = OSMService()
dem_service = DEMService()
rainfall_service = RainfallService()
soil_service = SoilService()

lstm = LSTMForecaster()
xgb_predictor = XGBoostPredictor()
unet = UNetSegmentor()
fusion = FloodRiskFusion()
decision = DecisionEngine()


@router.post("/predict")
async def predict_flood_risk(
    district_name: str = Query(..., description='e.g. "Chennai"'),
    include_unet: bool = Query(False, description="Run U-Net segmentation (requires satellite image)"),
    satellite_image: Optional[List] = Body(None, description="Pre-processed image array (H×W×C) as nested list"),
):
    """
    Full AI prediction pipeline for a district (cached for fast delivery).
    """
    district_meta = _resolve_district_meta(district_name)
    sat_hash = "none"
    if satellite_image is not None:
        if len(satellite_image) > 1024 or (
            satellite_image and isinstance(satellite_image[0], list) and len(satellite_image[0]) > 1024
        ):
            raise HTTPException(413, "satellite_image exceeds maximum allowed dimensions (1024x1024)")
        sat_hash = hashlib.sha256(json.dumps(satellite_image, separators=(",", ":")).encode("utf-8")).hexdigest()[:16]

    cache_key = f"{district_name.strip().lower()}_{include_unet}_{sat_hash}"
    cached_resp = _PREDICT_CACHE.get(cache_key)
    if cached_resp is not None:
        logger.info("Serving cached predict response for %s", district_name)
        return cached_resp

    place = f"{district_name}, India" if "india" not in district_name.lower() else district_name

    # ── 1. Static GIS layers (persisted on disk per district) ─────────
    cached_static = load_static_grid(district_name)
    if cached_static is not None:
        grid, bounds = cached_static
        osm_data = {}
    else:
        osm_data = osm_service.fetch_district_data(place)
        if osm_data is None:
            raise HTTPException(404, f"Could not resolve '{district_name}' on OpenStreetMap")

        bounds = tuple(osm_data["boundary"].total_bounds)
        grid = create_grid(bounds, cell_size_m=settings.GRID_SIZE_METERS)
        grid = osm_service.calculate_features(grid, osm_data)

        dem_src = dem_service.fetch_dem(bounds)
        grid = dem_service.calculate_terrain_features(grid, dem_src)
        save_static_grid(district_name, grid, bounds)

    center_lat = (bounds[1] + bounds[3]) / 2
    center_lon = (bounds[0] + bounds[2]) / 2

    # ── 2. Dynamic weather layer ──────────────────────────────────────
    rainfall = await rainfall_service.get_forecast(center_lat, center_lon)
    soil = soil_service.get_soil_properties(center_lat, center_lon)
    soil_moisture_pct = rainfall.get("soil_moisture_pct", 50.0)

    # ── 3. LSTM → flood risk probability ──────────────────────────────
    #    Build 7-day daily rainfall strictly from past Open-Meteo hourly data
    #    (excluding future forecast hours), then let LSTM score temporal trend.
    hourly_precip = rainfall.get("past_hourly_precipitation") or rainfall.get("hourly_precipitation", [])
    if len(hourly_precip) >= 24 * 7:
        daily_rain = [
            sum(hourly_precip[i * 24:(i + 1) * 24])
            for i in range(len(hourly_precip) // 24)
        ][-7:]
    else:
        daily_rain = [rainfall.get("current_rainfall_mm", 0.0)] * 7

    lstm_flood_risk = lstm.predict_simple(daily_rain, soil_moisture=soil_moisture_pct)
    logger.info("LSTM flood risk: %.3f", lstm_flood_risk)

    # ── 4. Enrich grid for XGBoost ────────────────────────────────────
    #    Use the actual current rainfall (not LSTM output) as the
    #    rain_forecast_mm feature for XGBoost.
    current_rain = rainfall.get("current_rainfall_mm", 0.0)
    grid = fusion.enrich_grid_with_forecast(grid, current_rain, soil_moisture_pct)

    # Attach soil columns from SoilService
    for key, val in soil.items():
        grid[f"soil_{key}"] = val

    # ── 5. XGBoost → per-cell spatial flood probability ───────────────
    import pandas as pd  # noqa: PLC0415

    n_cells = len(grid)
    clay_val = soil.get("clay_pct") if soil.get("clay_pct") is not None else 30.0
    sand_val = soil.get("sand_pct") if soil.get("sand_pct") is not None else 40.0
    perm_val = soil.get("permeability") if soil.get("permeability") is not None else 0.5

    feature_df = pd.DataFrame({
        "dist_to_river_m": grid.get("dist_to_river_m", pd.Series([1000.0] * n_cells)),
        "dist_to_drain_m": grid.get("dist_to_drain_m", pd.Series([1000.0] * n_cells)),
        "drainage_density": grid.get("drainage_density", pd.Series([0.0] * n_cells)),
        "building_density": grid.get("building_density", pd.Series([0.0] * n_cells)),
        "road_density": grid.get("road_density", pd.Series([0.0] * n_cells)),
        "elevation_m": grid.get("elevation_m", pd.Series([500.0] * n_cells)),
        "slope_deg": grid.get("slope_deg", pd.Series([5.0] * n_cells)),
        "rainfall_current_rainfall_mm": grid.get("rain_forecast_mm", pd.Series([current_rain] * n_cells)),
        "rainfall_soil_moisture_pct": grid.get("soil_moisture_pct", pd.Series([soil_moisture_pct] * n_cells)),
        "soil_clay_pct": grid.get("soil_clay_pct", pd.Series([clay_val] * n_cells)),
        "soil_sand_pct": grid.get("soil_sand_pct", pd.Series([sand_val] * n_cells)),
        "soil_permeability": grid.get("soil_permeability", pd.Series([perm_val] * n_cells)),
    })[FEATURE_COLUMNS]
    xgb_raw_proba = xgb_predictor.predict_proba(feature_df, calibrated=False)
    xgb_flood_proba = xgb_predictor.predict_proba(feature_df, calibrated=True)
    cell_drivers = xgb_predictor.explain_top_features(feature_df, top_k=3)

    # ── Ensemble: weights loaded from models/ensemble_weights.json via config.py ──
    import numpy as np  # noqa: PLC0415

    w_lstm = settings.ENSEMBLE_W_LSTM
    w_xgb = settings.ENSEMBLE_W_XGB
    rain_ok = not bool(rainfall.get("is_fallback", False))
    osm_ok = not bool(osm_data.get("data_unavailable"))
    dem_ok = bool("elevation_m" in grid and grid["elevation_m"].notna().any())
    data_complete = rain_ok and osm_ok and dem_ok

    grid["raw_probability"] = np.round(np.clip(xgb_raw_proba, 0.0, 1.0), 4)
    grid["flood_probability"] = np.clip(
        w_lstm * lstm_flood_risk + w_xgb * xgb_flood_proba,
        0.0,
        1.0,
    )
    grid["calibrated"] = xgb_predictor.is_calibrated
    grid["confidence_tag"] = [
        xgb_predictor.compute_confidence_tag(p, data_complete=data_complete)
        for p in grid["flood_probability"]
    ]
    grid["top_drivers"] = cell_drivers
    grid["risk_level"] = pd.cut(
        grid["flood_probability"],
        bins=[0, 0.25, 0.45, 0.65, 0.85, 1.01],
        labels=["MINIMAL", "LOW", "MEDIUM", "HIGH", "CRITICAL"],
        right=False,
    ).astype(str)

    # ── 6. U-Net → flood inundation mask (optional) ───────────────────
    flood_polygons_geojson = None
    flood_polygons_gdf = None
    if include_unet and satellite_image is not None:
        import numpy as np  # noqa: PLC0415

        img_arr = np.array(satellite_image, dtype=np.float32)
        mask = unet.segment(img_arr)
        flood_polygons_gdf = fusion.mask_to_polygons(mask, bounds)
        if not flood_polygons_gdf.empty:
            flood_polygons_geojson = json.loads(flood_polygons_gdf.to_json())

    # ── 7. GIS overlay → affected areas ───────────────────────────────
    affected = fusion.find_affected_areas(
        flood_polygons_gdf if flood_polygons_gdf is not None else __import__("geopandas").GeoDataFrame(geometry=[]),
        villages=None,   # TODO: load from PostGIS / Bhuvan boundary once available
        hospitals=osm_data.get("hospitals"),
        shelters=osm_data.get("shelters"),
        roads=osm_data.get("roads"),
    )

    # ── 8. Decision Engine ────────────────────────────────────────────
    risk_scores = grid["flood_probability"].tolist()
    severity = decision.flood_severity_score(risk_scores)
    infra_risk = decision.infrastructure_risk(
        affected.get("affected_hospitals", []), affected
    )
    priorities = decision.compute_rescue_priorities(grid, affected)
    evac_routes = decision.evacuation_routes(
        affected.get("affected_villages", []),
        affected.get("evacuation_assets", []),
    )
    auto_alerts = decision.generate_alerts(district_name, severity, priorities)

    # ── 9. Assemble response ──────────────────────────────────────────
    risk_map_geojson = json.loads(grid.to_json())
    risk_distribution = grid["risk_level"].value_counts().to_dict()

    now_iso = datetime.now(timezone.utc).isoformat()
    probs_arr = grid["flood_probability"].to_numpy()
    crit_count = int(risk_distribution.get("CRITICAL", 0))
    high_count = int(risk_distribution.get("HIGH", 0))
    try:
        log_prediction(
            district=district_meta["canonical_name"],
            rainfall_mm=current_rain,
            soil_moisture_pct=soil_moisture_pct,
            mean_probability=float(np.mean(probs_arr)) if len(probs_arr) else 0.0,
            max_probability=float(np.max(probs_arr)) if len(probs_arr) else 0.0,
            p95_probability=float(np.percentile(probs_arr, 95)) if len(probs_arr) else 0.0,
            total_cells=len(grid),
            critical_cells=crit_count,
            high_cells=high_count,
            is_fallback=bool(rainfall.get("is_fallback", False)),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to log prediction history: %s", exc)

    temporal_trend = {
        "lstm_probability": round(float(lstm_flood_risk), 3),
        "informational_only": True,
        "note": "LSTM 7-day rainfall-trend signal (informational; not blended into score when w_lstm=0.00)",
    }
    payload = {
        "district": district_meta["canonical_name"],
        "district_metadata": district_meta,
        "weights_source": settings.ENSEMBLE_WEIGHTS_SOURCE,
        "temporal_trend": temporal_trend,
        "risk_map": {
            "type": "FeatureCollection",
            "features": risk_map_geojson["features"],
        },
        "flood_polygons": flood_polygons_geojson,
        "severity": severity,
        "affected_areas": {
            **affected,
            "infrastructure": infra_risk,
        },
        "rescue_priorities": priorities,
        "evacuation_routes": evac_routes,
        "alerts": auto_alerts,
        "pipeline_metadata": {
            "district": district_meta["canonical_name"],
            "district_bounds": list(bounds),
            "district_provenance": district_meta["provenance"],
            "grid_size_m": settings.GRID_SIZE_METERS,
            "total_cells": len(grid),
            "lstm_flood_risk": round(lstm_flood_risk, 3),
            "temporal_trend": temporal_trend,
            "current_rainfall_mm": round(current_rain, 2),
            "soil_moisture_pct": round(soil_moisture_pct, 1),
            "ensemble_weights": {"lstm": w_lstm, "xgboost": w_xgb},
            "weights_source": settings.ENSEMBLE_WEIGHTS_SOURCE,
            "calibrated": xgb_predictor.is_calibrated,
            "calibration_applied_to": "xgboost_only" if xgb_predictor.is_calibrated else None,
            "risk_distribution": risk_distribution,
            "unet_enabled": include_unet,
            "data_quality": {
                "rainfall": rainfall.get("data_quality", "unknown"),
                "rainfall_is_fallback": rainfall.get("is_fallback", False),
                "soil": soil.get("data_quality", "unknown"),
                "osm_available": osm_ok,
                "dem_available": dem_ok,
                "fetched_at": rainfall.get("fetched_at") or now_iso,
                "sources": {
                    "open_meteo": {
                        "status": "fallback" if rainfall.get("is_fallback") else "live",
                        "fetched_at": rainfall.get("fetched_at") or now_iso,
                    },
                    "osm": {
                        "status": "cached_or_live" if osm_ok else "unavailable",
                        "fetched_at": now_iso,
                    },
                    "dem": {
                        "status": "cached_or_live" if dem_ok else "unavailable",
                        "fetched_at": now_iso,
                    },
                },
            },
            "timestamp": now_iso,
            "models_used": ["LSTM (Keras)", "XGBoost", "U-Net" if include_unet else None],
        },
    }
    _PREDICT_CACHE.set(cache_key, payload)
    return payload


@router.get("/infrastructure-risk")
async def get_infrastructure_risk(
    lat: float = Query(...),
    lon: float = Query(...),
    radius_m: int = Query(5000, description="Search radius in metres"),
):
    """
    Point-level infrastructure risk snapshot: hospitals and shelters
    within `radius_m` of the given coordinates, with their flood risk
    from the nearest grid cell.
    """
    osm_data = osm_service.fetch_district_data(f"{lat},{lon}")  # rough label
    if osm_data is None:
        return {"hospitals": [], "shelters": [], "message": "No OSM data for this location"}

    return {
        "location": {"lat": lat, "lon": lon, "radius_m": radius_m},
        "hospitals": len(osm_data.get("hospitals", [])),
        "shelters": len(osm_data.get("shelters", [])),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


class CustomScenarioRequest(BaseModel):
    rainfall_24h_mm: float = Field(120.0, ge=0.0, le=1000.0)
    soil_moisture_pct: float = Field(80.0, ge=0.0, le=100.0)
    elevation_m: float = Field(1400.0, ge=0.0, le=8000.0)
    slope_deg: float = Field(22.0, ge=0.0, le=90.0)
    dist_to_river_m: float = Field(150.0, ge=0.0, le=50000.0)
    urban_density_pct: float = Field(40.0, ge=0.0, le=100.0)
    district: Optional[str] = "The Nilgiris"


@router.post("/predict/custom")
async def predict_custom_scenario(req: CustomScenarioRequest):
    """
    Interactive custom scenario simulation prediction.
    Ensemble blends LSTM temporal intensity + XGBoost terrain spatial classifier.
    """
    import numpy as np
    import pandas as pd

    daily_rain = [req.rainfall_24h_mm / 7.0] * 7
    lstm_risk = float(lstm.predict_simple(daily_rain, soil_moisture=req.soil_moisture_pct))
    lstm_source = "lstm" if lstm.is_loaded else "heuristic"

    feature_df = pd.DataFrame([{
        "dist_to_river_m": req.dist_to_river_m,
        "dist_to_drain_m": req.dist_to_river_m * 0.8,
        "drainage_density": 0.5,
        "building_density": req.urban_density_pct * 0.4,
        "road_density": req.urban_density_pct * 0.2,
        "elevation_m": req.elevation_m,
        "slope_deg": req.slope_deg,
        "rainfall_current_rainfall_mm": req.rainfall_24h_mm,
        "rainfall_soil_moisture_pct": req.soil_moisture_pct,
        "soil_clay_pct": 30.0,
        "soil_sand_pct": 40.0,
        "soil_permeability": 0.5,
    }])[FEATURE_COLUMNS]
    xgb_raw = float(xgb_predictor.predict_proba(feature_df, calibrated=False)[0])
    xgb_proba = float(xgb_predictor.predict_proba(feature_df, calibrated=True)[0])
    xgb_source = "xgboost" if xgb_predictor.is_loaded else "heuristic"
    custom_drivers = xgb_predictor.explain_top_features(feature_df, top_k=3)[0]

    w_lstm = settings.ENSEMBLE_W_LSTM
    w_xgb = settings.ENSEMBLE_W_XGB
    blended_risk = float(np.clip(w_lstm * lstm_risk + w_xgb * xgb_proba, 0.0, 1.0))
    confidence_tag = xgb_predictor.compute_confidence_tag(blended_risk, data_complete=True)

    slope_norm = max(0.0, (req.slope_deg - 10.0) / 35.0)
    landslide_risk = float(
        np.clip(
            0.45 * slope_norm
            + 0.35 * (req.soil_moisture_pct / 100.0)
            + 0.20 * min(1.0, req.rainfall_24h_mm / 300.0),
            0.0,
            1.0,
        )
    )

    if blended_risk >= 0.85:
        risk_level = "CRITICAL"
        action = "Immediate evacuation recommended (prototype advisory)."
    elif blended_risk >= 0.65:
        risk_level = "HIGH"
        action = "High flood alert. Preposition rescue teams and monitor bridges."
    elif blended_risk >= 0.45:
        risk_level = "MEDIUM"
        action = "Precautionary watch. Clear drainage blockages."
    elif blended_risk >= 0.25:
        risk_level = "LOW"
        action = "Normal advisory. Monitor rainfall."
    else:
        risk_level = "MINIMAL"
        action = "Minimal hazard. Baseline conditions."

    est_depth = round(blended_risk * max(0.2, 1.0 - req.slope_deg / 60.0) * 3.2, 2)
    time_to_surge = round(max(0.8, 5.0 - blended_risk * 3.5), 1)

    interval_info = get_probability_interval_details(blended_risk)
    return {
        "source": xgb_source,
        "model_sources": {
            "xgboost": xgb_source,
            "lstm": lstm_source,
        },
        "flood_probability": round(blended_risk, 3),
        "raw_xgboost_probability": round(xgb_raw, 3),
        "calibrated": xgb_predictor.is_calibrated,
        "calibration_applied_to": "xgboost_only" if xgb_predictor.is_calibrated else None,
        "weights_source": settings.ENSEMBLE_WEIGHTS_SOURCE,
        "temporal_trend": {
            "lstm_probability": round(lstm_risk, 3),
            "informational_only": True,
            "note": "LSTM 7-day rainfall-trend signal (informational; not blended into score when w_lstm=0.00)",
        },
        "confidence_tag": confidence_tag,
        "top_drivers": custom_drivers,
        "risk_level": risk_level,
        "hazard": "combined",
        "probability_interval": interval_info["probability_interval"],
        "probability_interval_status": interval_info["probability_interval_status"],
        "interval_provenance": interval_info["interval_provenance"],
        "landslide_susceptibility": round(landslide_risk, 3),
        "estimated_inundation_m": est_depth,
        "time_to_surge_hours": time_to_surge,
        "indicative_estimate_fields": ["estimated_inundation_m", "time_to_surge_hours", "landslide_susceptibility"],
        "indicative_estimate_note": "indicative estimate (empirical formula, not 2D hydrodynamic routing)",
        "ensemble_breakdown": {
            "lstm_temporal_risk": round(lstm_risk, 3),
            "xgboost_spatial_risk": round(xgb_proba, 3),
            "weights": {"lstm": w_lstm, "xgboost": w_xgb},
            "weights_source": settings.ENSEMBLE_WEIGHTS_SOURCE,
        },
        "recommended_action": action,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/history")
async def get_history(
    district: Optional[str] = Query(None, description="Optional district filter"),
    limit: int = Query(50, ge=1, le=500),
):
    """Return logged live /predict monitoring history (SQLite)."""
    items = get_prediction_history(district=district, limit=limit)
    return {"district": district, "count": len(items), "items": items}


@router.get("/districts")
async def list_supported_districts():
    """Return supported districts with spatial extent and data provenance metadata."""
    seen = {}
    for meta in SUPPORTED_DISTRICTS.values():
        seen[meta["canonical_name"]] = meta
    return {"districts": list(seen.values())}


@router.get("/model-status")
async def get_model_status():
    """Report whether each ML model artifact loaded or fell back to a heuristic."""
    return {
        "xgboost": xgb_predictor.status,
        "xgboost_calibrated": xgb_predictor.is_calibrated,
        "lstm": lstm.status,
        "unet": unet.status,
        "model_dir": str(settings.MODEL_DIR),
    }


import json
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app.config import settings
from app.services.dem_service import DEMService
from app.services.osm_service import OSMService
from app.services.rainfall_service import RainfallService
from app.services.risk_engine import RiskEngine
from app.services.river_service import RiverService
from app.services.soil_service import SoilService
from app.utils.cache import BoundedTTLCache
from app.utils.grid import create_grid
from app.utils.grid_cache import load_static_grid, save_static_grid

router = APIRouter(prefix="/api/v1", tags=["risk"])

_RISK_CACHE = BoundedTTLCache(max_entries=16, ttl_seconds=900)

osm_service = OSMService()
dem_service = DEMService()
rainfall_service = RainfallService()
river_service = RiverService()
soil_service = SoilService()
risk_engine = RiskEngine()


@router.get("/risk-map/{district_name}")
async def get_risk_map(district_name: str):
    """
    End-to-end pipeline for one district (with fast in-memory caching):
    OSM (hydrology/infra) + DEM (terrain) + rainfall/soil (live)
    -> grid -> weighted risk score -> GeoJSON.
    """
    cache_key = district_name.strip().lower()
    cached = _RISK_CACHE.get(cache_key)
    if cached is not None:
        return cached
    place = f"{district_name}, India" if "india" not in district_name.lower() else district_name

    cached_static = load_static_grid(district_name)
    if cached_static is not None:
        grid, bounds = cached_static
    else:
        osm_data = osm_service.fetch_district_data(place)
        if osm_data is None:
            raise HTTPException(
                status_code=404,
                detail=f"Could not resolve district '{district_name}' on OpenStreetMap",
            )

        bounds = tuple(osm_data["boundary"].total_bounds)
        grid = create_grid(bounds, cell_size_m=settings.GRID_SIZE_METERS)
        grid = osm_service.calculate_features(grid, osm_data)

        dem_src = dem_service.fetch_dem(bounds)
        grid = dem_service.calculate_terrain_features(grid, dem_src)
        save_static_grid(district_name, grid, bounds)

    center_lat = (bounds[1] + bounds[3]) / 2
    center_lon = (bounds[0] + bounds[2]) / 2
    rainfall = await rainfall_service.get_forecast(center_lat, center_lon)
    radar_meta = await rainfall_service.get_current_rainfall(center_lat, center_lon)
    soil = soil_service.get_soil_properties(center_lat, center_lon)

    grid = risk_engine.calculate_risk(grid, rainfall, soil)

    features = json.loads(grid.to_json())["features"]
    risk_distribution = grid["risk_level"].value_counts().to_dict()

    payload = {
        "type": "FeatureCollection",
        "features": features,
        "metadata": {
            "district": district_name,
            "grid_size_m": settings.GRID_SIZE_METERS,
            "total_cells": len(grid),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "risk_distribution": risk_distribution,
            "rainfall_source": rainfall.get("source"),
            "data_quality": {
                "rainfall": rainfall.get("data_quality", "unknown"),
                "rainfall_is_fallback": rainfall.get("is_fallback", False),
                "soil": soil.get("data_quality", "unknown"),
                "radar_available": radar_meta.get("radar_available", False),
            },
            "radar": radar_meta,
        },
    }
    _RISK_CACHE.set(cache_key, payload)
    return payload


@router.get("/river-levels/{lat}/{lon}")
async def get_river_levels(lat: float, lon: float):
    """Real-time & 7-day river discharge (m^3/s) from Open-Meteo GloFAS."""
    return await river_service.get_river_discharge(lat, lon)


@router.get("/current-conditions/{lat}/{lon}")
async def get_current_conditions(lat: float, lon: float):
    """Point-level real-time weather, river discharge, and soil snapshot."""
    rainfall = await rainfall_service.get_forecast(lat, lon)
    radar_meta = await rainfall_service.get_current_rainfall(lat, lon)
    river = await river_service.get_river_discharge(lat, lon)
    soil = soil_service.get_soil_properties(lat, lon)

    return {
        "location": {"lat": lat, "lon": lon},
        "rainfall": rainfall,
        "river_discharge": river,
        "wind": {
            "speed_kmh": rainfall.get("wind_speed_kmh", 0),
            "direction_deg": rainfall.get("wind_direction_deg", 0),
            "gusts_kmh": rainfall.get("wind_gusts_kmh", 0),
        },
        "temperature": {
            "celsius": rainfall.get("celsius", 0),
            "feels_like_c": rainfall.get("feels_like_c", 0),
            "humidity_pct": rainfall.get("humidity_pct", 0),
        },
        "radar": radar_meta,
        "soil": soil,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

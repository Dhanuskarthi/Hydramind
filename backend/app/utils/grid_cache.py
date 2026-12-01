"""
Persistent disk cache for static per-district GIS grids (OSM + DEM features).

Avoids re-fetching OpenStreetMap and SRTM DEM on every process restart or
in-memory cache miss, leaving only live weather + model inference at request time.
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Optional, Tuple

import geopandas as gpd

from app.config import settings

logger = logging.getLogger(__name__)


def _slug(district_name: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", district_name.strip().lower()).strip("_")
    return cleaned or "district"


def load_static_grid(
    district_name: str,
    cache_dir: Optional[Path] = None,
) -> Optional[Tuple[gpd.GeoDataFrame, Tuple[float, float, float, float]]]:
    """Load a precomputed static grid + bounds from disk if present."""
    base = Path(cache_dir or settings.GRID_CACHE_DIR)
    slug = _slug(district_name)
    geojson_path = base / f"{slug}.geojson"
    meta_path = base / f"{slug}.meta.json"

    if not geojson_path.exists() or not meta_path.exists():
        return None
    try:
        grid = gpd.read_file(geojson_path)
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        bounds = tuple(float(x) for x in meta["bounds"])
        if len(bounds) != 4 or grid.empty:
            return None
        logger.info("Loaded static grid from disk cache: %s (%d cells)", geojson_path, len(grid))
        return grid, bounds  # type: ignore[return-value]
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to read static grid cache %s: %s", geojson_path, exc)
        return None


def save_static_grid(
    district_name: str,
    grid: gpd.GeoDataFrame,
    bounds: Tuple[float, float, float, float],
    cache_dir: Optional[Path] = None,
) -> Optional[Path]:
    """Persist a static OSM+DEM grid to disk as GeoJSON + bounds metadata."""
    base = Path(cache_dir or settings.GRID_CACHE_DIR)
    base.mkdir(parents=True, exist_ok=True)
    slug = _slug(district_name)
    geojson_path = base / f"{slug}.geojson"
    meta_path = base / f"{slug}.meta.json"

    try:
        grid.to_file(geojson_path, driver="GeoJSON")
        meta_path.write_text(
            json.dumps({"district": district_name, "bounds": list(bounds), "cells": len(grid)}),
            encoding="utf-8",
        )
        logger.info("Saved static grid to disk cache: %s (%d cells)", geojson_path, len(grid))
        return geojson_path
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to write static grid cache %s: %s", geojson_path, exc)
        return None

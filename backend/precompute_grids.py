"""
Precompute and persist static OSM + DEM grids for default districts.

Usage:
    cd backend
    .\\venv\\Scripts\\python.exe precompute_grids.py --district "Nilgiris"
"""
from __future__ import annotations

import argparse
from app.config import settings
from app.services.dem_service import DEMService
from app.services.osm_service import OSMService
from app.utils.grid import create_grid
from app.utils.grid_cache import save_static_grid


def precompute(district_name: str) -> bool:
    osm = OSMService()
    dem = DEMService()
    place = f"{district_name}, India" if "india" not in district_name.lower() else district_name
    osm_data = osm.fetch_district_data(place)
    if osm_data is None:
        print(f"Could not resolve '{district_name}' via OSM.")
        return False

    bounds = tuple(osm_data["boundary"].total_bounds)
    grid = create_grid(bounds, cell_size_m=settings.GRID_SIZE_METERS)
    grid = osm.calculate_features(grid, osm_data)
    dem_src = dem.fetch_dem(bounds)
    grid = dem.calculate_terrain_features(grid, dem_src)
    path = save_static_grid(district_name, grid, bounds)
    print(f"Precomputed {len(grid)} cells for {district_name} -> {path}")
    return path is not None


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--district", default="Nilgiris")
    args = parser.parse_args()
    precompute(args.district)

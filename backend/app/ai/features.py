"""
Shared ML feature definitions for HydraMind.

Single source of truth imported by both training (ml_models/train_susceptibility.py)
and inference (backend/app/ai/xgboost_predictor.py, backend/app/routers/predict.py)
so feature names and order never drift.
"""

FEATURE_COLUMNS: list[str] = [
    "dist_to_river_m",
    "dist_to_drain_m",
    "drainage_density",
    "building_density",
    "road_density",
    "elevation_m",
    "slope_deg",
    "rainfall_current_rainfall_mm",
    "rainfall_soil_moisture_pct",
    "soil_clay_pct",
    "soil_sand_pct",
    "soil_permeability",
]

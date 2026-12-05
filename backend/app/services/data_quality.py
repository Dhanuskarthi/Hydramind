"""
Common Data-Quality Validation Layer
====================================
Validates incoming meteorological, hydrological, soil, and satellite inputs for:
  - coordinate validity
  - missing / NaN values
  - invalid or stale timestamps
  - duplicate observations
  - physical unit / outlier bounds
  - satellite image shape & no-data checks
"""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Sequence


class DataQualityValidator:
    @staticmethod
    def validate_coordinates(lat: float, lon: float) -> list[str]:
        issues: list[str] = []
        if not (-90.0 <= lat <= 90.0):
            issues.append(f"invalid_latitude:{lat}")
        if not (-180.0 <= lon <= 180.0):
            issues.append(f"invalid_longitude:{lon}")
        return issues

    @staticmethod
    def validate_timestamp(ts_str: str | None, max_age_seconds: int = 7200) -> tuple[bool, int | None, list[str]]:
        if not ts_str:
            return False, None, ["missing_timestamp"]
        try:
            norm = ts_str.replace("Z", "+00:00")
            dt = datetime.fromisoformat(norm)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            age = int((datetime.now(timezone.utc) - dt).total_seconds())
            issues: list[str] = []
            if age > max_age_seconds:
                issues.append(f"stale_observation:{age}s")
            return True, max(0, age), issues
        except ValueError:
            return False, None, [f"invalid_timestamp:{ts_str}"]

    @staticmethod
    def detect_duplicates(timestamps: Sequence[str]) -> int:
        seen = set()
        dups = 0
        for t in timestamps:
            if t in seen:
                dups += 1
            else:
                seen.add(t)
        return dups

    @staticmethod
    def validate_rainfall_payload(payload: dict[str, Any], lat: float, lon: float) -> dict[str, Any]:
        issues = DataQualityValidator.validate_coordinates(lat, lon)
        rain = payload.get("current_rainfall_mm")
        soil = payload.get("soil_moisture_pct")

        if rain is None or (isinstance(rain, float) and math.isnan(rain)):
            issues.append("missing_current_rainfall")
        elif not (0.0 <= float(rain) <= 500.0):
            issues.append(f"outlier_rainfall_mm_hr:{rain}")

        if soil is not None and not (0.0 <= float(soil) <= 100.0):
            issues.append(f"outlier_soil_moisture_pct:{soil}")

        obs_ts = payload.get("observation_time") or payload.get("fetched_at")
        _, age_s, ts_issues = DataQualityValidator.validate_timestamp(obs_ts, max_age_seconds=10800)
        issues.extend(ts_issues)

        return {
            "valid": len(issues) == 0,
            "issues": issues,
            "freshness_seconds": age_s,
            "units": {"rainfall": "mm", "soil_moisture": "%", "wind_speed": "km/h"},
        }

    @staticmethod
    def validate_satellite_array(arr: Any) -> dict[str, Any]:
        import numpy as np

        issues: list[str] = []
        np_arr = np.asarray(arr, dtype=np.float32)
        if np_arr.ndim != 3:
            issues.append(f"invalid_ndim:{np_arr.ndim}")
        if np_arr.size == 0:
            issues.append("empty_satellite_array")
        elif np.isnan(np_arr).any():
            issues.append("contains_nan_pixels")
        return {"valid": len(issues) == 0, "shape": list(np_arr.shape), "issues": issues}

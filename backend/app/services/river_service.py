"""
River Discharge & Flood-Stage Service (Open-Meteo GloFAS Flood API)
====================================================================
Free, key-less global river discharge telemetry (m³/s) from Copernicus GloFAS
via Open-Meteo (`https://flood-api.open-meteo.com/v1/flood`).
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

import aiohttp

logger = logging.getLogger(__name__)

OPEN_METEO_FLOOD_URL = "https://flood-api.open-meteo.com/v1/flood"


class RiverService:
    async def get_river_discharge(self, lat: float, lon: float) -> dict:
        """Fetch latest + 7-day river discharge (m^3/s) for a coordinate."""
        params = {
            "latitude": lat,
            "longitude": lon,
            "daily": "river_discharge,river_discharge_mean,river_discharge_max",
            "past_days": 7,
            "forecast_days": 3,
        }
        fetched_at = datetime.now(timezone.utc).isoformat()
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(OPEN_METEO_FLOOD_URL, params=params, timeout=12) as resp:
                    if resp.status != 200:
                        text = await resp.text()
                        raise RuntimeError(f"HTTP {resp.status}: {text}")
                    data = await resp.json()

            daily = data.get("daily", {})
            times = daily.get("time", [])
            discharge = [float(x) if x is not None else 0.0 for x in daily.get("river_discharge", [])]
            discharge_mean = [float(x) if x is not None else 0.0 for x in daily.get("river_discharge_mean", [])]

            if not discharge:
                return {
                    "available": False,
                    "data_quality": "unavailable",
                    "is_fallback": True,
                    "source": "Open-Meteo GloFAS",
                    "fetched_at": fetched_at,
                }

            today_idx = min(len(discharge) - 1, 7) if len(discharge) > 7 else len(discharge) - 1
            current_q = discharge[today_idx]
            baseline_q = discharge_mean[today_idx] if today_idx < len(discharge_mean) else current_q
            anomaly_ratio = round(current_q / max(baseline_q, 0.1), 2)

            return {
                "available": True,
                "data_quality": "live",
                "is_fallback": False,
                "source": "Open-Meteo GloFAS",
                "river_discharge_m3s": round(current_q, 2),
                "mean_discharge_m3s": round(baseline_q, 2),
                "anomaly_ratio": anomaly_ratio,
                "dates": times,
                "daily_discharge_m3s": discharge,
                "fetched_at": fetched_at,
            }
        except Exception as exc:  # noqa: BLE001
            logger.warning("Open-Meteo Flood API fetch failed: %s", exc)
            return {
                "available": False,
                "data_quality": "unavailable",
                "is_fallback": True,
                "source": "Open-Meteo GloFAS",
                "fetched_at": fetched_at,
                "error": str(exc),
            }

"""
Dynamic weather layer - the part OSM cannot provide.

Two free, key-less APIs are combined:
  * RainViewer  -> live radar, ~2 minute updates, best for "is it raining now"
  * Open-Meteo  -> forecast + soil moisture, ~15 minute updates

Both are queried concurrently and fused into one dict per location.
"""
import asyncio
import logging
from datetime import datetime, timezone

import aiohttp

from app.services.data_quality import DataQualityValidator

logger = logging.getLogger(__name__)

RAINVIEWER_URL = "https://api.rainviewer.com/public/weather-maps.json"
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


class RainfallService:
    async def get_current_rainfall(self, lat: float, lon: float) -> dict:
        """
        RainViewer's public endpoint returns tile paths, not point values.
        Decoding the actual radar tile for a lat/lon needs a raster fetch +
        colour decode (see docs/rainviewer_tile_decode.md for the full
        implementation). For the MVP grid-level score we treat the fused
        Open-Meteo current precipitation as the primary real-time number
        and keep this call to expose RainViewer's freshness metadata.
        """
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(RAINVIEWER_URL, timeout=15) as resp:
                    data = await resp.json()

            past = data.get("radar", {}).get("past", [])
            nowcast = data.get("radar", {}).get("nowcast", [])
            latest = past[-1] if past else None
            fetched_at = datetime.now(timezone.utc).isoformat()
            radar_ts = latest["time"] if latest else None

            return {
                "radar_available": latest is not None,
                "radar_last_updated": (
                    datetime.fromtimestamp(radar_ts, tz=timezone.utc).isoformat()
                    if radar_ts else None
                ),
                "freshness_seconds": (
                    max(0, int(datetime.now(timezone.utc).timestamp() - radar_ts))
                    if radar_ts else None
                ),
                "nowcast_frames": len(nowcast),
                "source": "RainViewer",
                "data_quality": "live" if latest is not None else "unavailable",
                "is_fallback": latest is None,
                "fetched_at": fetched_at,
            }
        except Exception as exc:  # noqa: BLE001
            logger.warning("RainViewer fetch failed: %s", exc)
            return {
                "radar_available": False,
                "source": "RainViewer",
                "data_quality": "unavailable",
                "is_fallback": True,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "error": str(exc),
            }

    async def get_forecast(self, lat: float, lon: float) -> dict:
        """Current precipitation, soil moisture and short-term forecast."""
        params = {
            "latitude": lat,
            "longitude": lon,
            "current": (
                "precipitation,rain,soil_moisture_0_to_1cm,relative_humidity_2m,"
                "temperature_2m,apparent_temperature,wind_speed_10m,wind_direction_10m,wind_gusts_10m"
            ),
            "hourly": "precipitation,precipitation_probability",
            "timezone": "auto",
            "past_days": 7,
            "forecast_days": 2,
        }
        try:
            data = None
            last_exc: Exception | None = None
            async with aiohttp.ClientSession() as session:
                for attempt in range(3):
                    try:
                        async with session.get(OPEN_METEO_URL, params=params, timeout=15) as resp:
                            if resp.status != 200:
                                text = await resp.text()
                                raise RuntimeError(f"HTTP {resp.status}: {text}")
                            data = await resp.json()
                            break
                    except Exception as exc:  # noqa: BLE001
                        last_exc = exc
                        if attempt < 2:
                            await asyncio.sleep(0.5 * (2**attempt))
            if data is None:
                raise last_exc or RuntimeError("Open-Meteo request failed")

            current = data.get("current", {})
            hourly = data.get("hourly", {})
            precip_series = [float(x or 0.0) for x in hourly.get("precipitation", [])]
            hourly_times = hourly.get("time", [])
            current_time = current.get("time", "")

            # Locate current hour index so past 7 days and future 24h forecast are never mixed
            now_idx = 0
            if hourly_times and current_time:
                current_hour_prefix = current_time[:13]
                for idx, t in enumerate(hourly_times):
                    if str(t).startswith(current_hour_prefix):
                        now_idx = idx
                        break
                else:
                    now_idx = max(0, len(precip_series) - 48)
            elif len(precip_series) > 48:
                now_idx = len(precip_series) - 48

            past_precip = precip_series[:now_idx] if now_idx > 0 else precip_series
            forecast_precip = precip_series[now_idx:] if now_idx < len(precip_series) else []
            forecast_probs = hourly.get("precipitation_probability", [])
            curr_prob = (
                forecast_probs[now_idx]
                if 0 <= now_idx < len(forecast_probs) and forecast_probs[now_idx] is not None
                else 0
            )
            fetched_at = datetime.now(timezone.utc).isoformat()

            rain_1h = forecast_precip[0] if forecast_precip else 0.0
            rain_3h = sum(forecast_precip[:3]) if forecast_precip else 0.0
            rain_6h = sum(forecast_precip[:6]) if forecast_precip else 0.0
            rain_24h = sum(forecast_precip[:24]) if forecast_precip else 0.0
            rain_72h_past = sum(past_precip[-72:]) if past_precip else 0.0
            dup_count = DataQualityValidator.detect_duplicates([str(t) for t in hourly_times])

            result = {
                "current_rainfall_mm": float(current.get("precipitation") or 0.0),
                "rainfall_intensity_mm_hr": rain_1h,
                "soil_moisture_pct": float(current.get("soil_moisture_0_to_1cm") or 0.0) * 100.0,
                "humidity_pct": current.get("relative_humidity_2m"),
                "celsius": current.get("temperature_2m", 0.0),
                "feels_like_c": current.get("apparent_temperature", 0.0),
                "wind_speed_kmh": current.get("wind_speed_10m", 0.0),
                "wind_direction_deg": current.get("wind_direction_10m", 0.0),
                "wind_gusts_kmh": current.get("wind_gusts_10m", 0.0),
                "rainfall_1hr_mm": rain_1h,
                "rainfall_3hr_mm": rain_3h,
                "rainfall_6hr_mm": rain_6h,
                "rainfall_24hr_mm": rain_24h,
                "rainfall_72hr_past_mm": rain_72h_past,
                "precipitation_probability_pct": curr_prob,
                "past_hourly_precipitation": past_precip,
                "hourly_precipitation": forecast_precip,
                "duplicate_hourly_timestamps": dup_count,
                "observation_time": current_time or fetched_at,
                "fetched_at": fetched_at,
                "source": "Open-Meteo",
                "data_quality": "live",
                "is_fallback": False,
            }
            result["quality_report"] = DataQualityValidator.validate_rainfall_payload(result, lat, lon)
            return result
        except Exception as exc:  # noqa: BLE001
            logger.warning("Open-Meteo fetch failed: %s", exc)
            return {
                "current_rainfall_mm": 0.0,
                "soil_moisture_pct": 0.0,
                "past_hourly_precipitation": [],
                "hourly_precipitation": [],
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "source": "Open-Meteo",
                "data_quality": "unavailable",
                "is_fallback": True,
                "error": str(exc),
            }

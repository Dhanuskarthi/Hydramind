# HydraMind — Prioritized Bug Report (`BUG_REPORT.md`)

## Critical / High Severity

### BUG-01: Open-Meteo `hourly.precipitation` Slicing Reads 7-Day-Old Data as "1hr/24hr Forecast"
- **File**: `backend/app/services/rainfall_service.py` (`RainfallService.get_forecast`) & `backend/app/routers/predict.py` (`predict_flood_risk`)
- **Severity**: **Critical**
- **Root Cause**: `get_forecast` passes `"past_days": 7, "forecast_days": 2` to Open-Meteo, returning ~216 hourly values starting 7 days ago (`index 0`). Yet lines 84–86 compute `rainfall_1hr_mm = precip_series[0]` and `rainfall_24hr_mm = sum(precip_series[:24])` (7 days in the past!), while `predict.py` line 107 takes `[-7:]` daily buckets which mixes **future forecast days** into the LSTM's "past 7 days" input.
- **Fix Plan**: Parse `hourly["time"]` vs `current["time"]` (or slice the past 7×24 hours before `now` for LSTM, and the next 1/3/24 hours from `now` for forecast totals).

### BUG-02: Prediction Cache Key Ignores `satellite_image` & Cache Is Unbounded
- **File**: `backend/app/routers/predict.py` (`_PREDICT_CACHE`, `predict_flood_risk`), `backend/app/routers/risk.py` (`_RISK_CACHE`)
- **Severity**: **High**
- **Root Cause**: `cache_key = f"{district_name.strip().lower()}_{include_unet}"` omits any hash/fingerprint of `satellite_image`, so two different satellite images return stale cached results. Additionally, `_PREDICT_CACHE` and `_RISK_CACHE` are plain dicts with no max-entry eviction (`OrderedDict` LRU), risking OOM on 512 MB Render instances.
- **Fix Plan**: Introduce a bounded TTL-LRU cache (`max_entries=16`), include a SHA-256 fingerprint of `satellite_image` in `cache_key`, and enforce a max payload dimension/size limit on `satellite_image`.

### BUG-03: Silent `None` / Hardcoded `0.75` Masking Missing Data & Placeholder Rescue Priorities
- **File**: `backend/app/services/decision_engine.py` (`compute_rescue_priorities`), `backend/app/routers/villages.py` (`get_villages`)
- **Severity**: **High**
- **Root Cause**: `compute_rescue_priorities` hardcodes `"flood_probability": 0.75` for every village, and `/villages/{district}` silently returns Nilgiris villages for any unknown district.
- **Fix Plan**: Compute real village/grid-cell risk from `grid["flood_probability"]` when available, return `404` or `data_unavailable: true` for unknown districts instead of faking Nilgiris, and clearly flag demo village datasets.

### BUG-04: Citizen App Simulates Critical Flood Alert via `Timer`
- **File**: `citizen_app/lib/main.dart` (`_checkLocationPermission`)
- **Severity**: **High**
- **Root Cause**: Hardcodes `LatLng(11.4064, 76.6932)` and sets `_riskLevel = "CRITICAL_RISK"` after a 4-second `Timer` regardless of actual conditions.
- **Fix Plan**: Wire `citizen_app` to real `GET /api/v1/alerts`, `GET /api/v1/current-conditions/{lat}/{lon}`, and `GET /api/v1/evacuation-route` with an explicit demo/offline badge when the backend is unreachable.

## Medium Severity

### BUG-05: `DEMService` Leaks Temporary GeoTIFF Files on Disk
- **File**: `backend/app/services/dem_service.py` (`fetch_dem`, `calculate_terrain_features`)
- **Severity**: **Medium**
- **Root Cause**: `tempfile.NamedTemporaryFile(suffix=".tif", delete=False)` is opened by `rasterio.open(tmp.name)` and never closed or unlinked, leaking `/tmp` disk space over time.
- **Fix Plan**: Close and delete the temporary `.tif` file in a `finally` block after `calculate_terrain_features` reads the raster.

### BUG-06: Deprecated `datetime.utcfromtimestamp()` & Missing Timezone/Freshness Metadata
- **File**: `backend/app/services/rainfall_service.py` (`get_current_rainfall`, `get_forecast`)
- **Severity**: **Medium**
- **Root Cause**: Uses deprecated naive `datetime.utcfromtimestamp()` and omits `fetched_at` / `data_quality` / `is_fallback` indicators.
- **Fix Plan**: Use `datetime.fromtimestamp(..., tz=timezone.utc)` and attach `fetched_at`, `is_fallback`, and `data_quality` to weather & soil service responses.

### BUG-07: Multi-Worker Duplicate Background Refresh Loops
- **File**: `backend/app/main.py` (`_background_refresh_loop`)
- **Severity**: **Medium**
- **Root Cause**: If Uvicorn/Gunicorn runs with `--workers > 1`, each worker spawns its own `_background_refresh_loop`.
- **Fix Plan**: Guard background refresh with a file lock / `ENABLE_BACKGROUND_REFRESH` setting so only one worker runs it.

### BUG-08: Hardcoded `POSTGRES_PASSWORD: hydramind` in `docker-compose.yml` & Unbounded `satellite_image` Input
- **File**: `docker-compose.yml`, `backend/app/routers/predict.py`
- **Severity**: **Medium**
- **Root Cause**: Plaintext default password in `docker-compose.yml`; `/predict` accepts arbitrarily large `satellite_image` JSON arrays.
- **Fix Plan**: Use `${POSTGRES_PASSWORD:-change_me}` env var in `docker-compose.yml` and validate `satellite_image` max dimensions (e.g., $\le 1024 \times 1024 \times 6$).

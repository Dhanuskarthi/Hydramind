# Pluggable Rainfall & River Providers

## 1. Rainfall Providers (`backend/app/services/rainfall_provider.py`)
- **`open_meteo` (default, active):** Public Open-Meteo Historical Archive & Forecast API (zero credentials required).
- **`imd_or_gpm_imerg` (optional stub):** Raises `NotConfiguredError` until you download local IMD gridded (`.grd`/`.nc`) or NASA GPM IMERG daily files and set `SECONDARY_RAINFALL_DIR`.
- **Offline comparison (`ml_models/compare_rainfall_providers.py`):** Compares Open-Meteo 24h rainfall against a second provider CSV (`date,lat,lon,rain_mm`) and reports mean bias and missed-cell rate (`>= 64.5 mm` threshold).

## 2. River Discharge & Gauge Providers
- **`glofas_river` (active):** Open-Meteo GloFAS river discharge API.
- **`cwc_gauges` (`ml_models/data/gauges/`):** Optional CWC / India-WRIS gauge CSV importer (`ml_models/import_gauges.py`) expecting columns `station_id,date,lat,lon,discharge_m3s,water_level_m,source_url`.

# HydraMind Data Sources & Label Provenance

**Last Checked / Download Attempt Date:** 2026-12-05

This document records the exact provenance, URLs, licences, and fallback status of every dataset used for training and evaluating HydraMind's models (`ml_models/evaluate_and_train.py`).

---

## 1. Label Preference Hierarchy (Phase B3)

`ml_models/fetch_open_data.py` and `ml_models/evaluate_and_train.py` check for ground-truth event labels in the following strict order:

| Priority | Source | Target Local File | Status in Repo | Licence | Access / Notes |
|---|---|---|---|---|---|
| **1 (Preferred)** | **GSI Bhukosh / NDMA / TN SDMA** Landslide & Flood Inventory | `ml_models/data/gsi_bhukosh_nilgiris_events.csv` | **Not bundled** (portal/login required) | Government of India Open Data / GSI Terms | Portal: https://bhukosh.gsi.gov.in/ (requires interactive map/layer export; no anonymous direct CSV API). |
| **2 (Secondary)** | **Copernicus EMS / Sentinel-1** Flood Extent Vector Masks (e.g. EMSR304) | `ml_models/data/copernicus_ems_flood_extent.geojson` | **Not bundled** (event AOI zip download) | Copernicus EMS Open License (CC-BY-4.0) | Portal: https://emergency.copernicus.eu/mapping/list-of-activations-rapid |
| **3 (Fallback)** | **Synthetic / Illustrative Nilgiris Proxy Dataset** | `ml_models/nilgiris_landslide_dataset.xlsx` | **Active fallback** | MIT (repo sample) | Rule-derived proxy labels (`Rainfall >= 64.5 mm` or `3d >= 100 mm & Soil >= 45%`, plus synthetic spatial proxy). **Not operational field truth.** |

---

## 2. Auxiliary Open Data Sources (No Login Required)

| Source | URL | Licence | Purpose | Status |
|---|---|---|---|---|
| **Open-Meteo Historical Weather Archive** | `https://archive-api.open-meteo.com/v1/archive` | CC-BY 4.0 | Real historical daily precipitation & soil moisture at the 4 Nilgiris `Monitoring_Stations` (`RS01`–`RS04`) | Scripted in `ml_models/fetch_open_data.py` |
| **Open-Meteo Forecast & GloFAS** | `https://api.open-meteo.com/v1/forecast`, `https://flood-api.open-meteo.com/v1/flood` | CC-BY 4.0 | Live rainfall, soil moisture, and river discharge in backend runtime | Live API |
| **OpenStreetMap (Overpass / OSMnx)** | `https://overpass-api.de/api/interpreter` | ODbL 1.0 | Static hydrology, buildings, roads, shelters | Live / cached grid |
| **OpenTopography SRTM 30m DEM** | `https://portal.opentopography.org/` | Public Domain / USGS | Elevation and slope | Live / cached grid |
| **ISRIC SoilGrids v2.0** | `https://rest.isric.org/soilgrids/v2.0/properties/query` | CC-BY 4.0 | Soil clay %, sand %, permeability | Live API |

---

## 3. How to Supply Real Labels (For Examiners / Future Runs)

If you download real event points from GSI Bhukosh, NDMA, or Copernicus EMS:

1. Place a CSV at `ml_models/data/gsi_bhukosh_nilgiris_events.csv` with columns:
   `date,lat,lon,location,event_occurred` (`event_occurred` in `{0, 1}`).
2. Or place a GeoJSON polygon file at `ml_models/data/copernicus_ems_flood_extent.geojson`.
3. Re-run:
   ```bash
   cd backend
   .\venv\Scripts\python.exe ..\ml_models\fetch_open_data.py
   .\venv\Scripts\python.exe ..\ml_models\evaluate_and_train.py
   ```
   The evaluation script will automatically detect the real label file and switch `Label Provenance` from `SYNTHETIC FALLBACK` to the verified source.

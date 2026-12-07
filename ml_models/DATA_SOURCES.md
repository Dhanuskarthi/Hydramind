# HydraMind Data Sources & Label Provenance

**Last Checked / Download Date:** `2026-12-07`

This document records the exact provenance, URLs, parameters, licences, and fallback status of every dataset used for training and evaluating HydraMind (`ml_models/evaluate_and_train.py`).

---

## 1. Real Observations (Round 4 Upgrade)

### 1.1 Real Historical Weather (`openmeteo_nilgiris_2018_2025.csv`)
- **Source:** Open-Meteo Historical Weather API (`https://archive-api.open-meteo.com/v1/archive`)
- **Licence:** CC-BY 4.0 (no login required)
- **Access Date:** `2026-12-07`
- **Query Parameters:** `latitude`, `longitude` for `RS01`–`RS04` (`Monitoring_Stations`), `start_date=2018-06-01`, `end_date=2025-12-31`, `daily=precipitation_sum`, `hourly=soil_moisture_0_to_7cm`, `timezone=Asia/Kolkata`, filtered to monsoon months `Jun–Dec` (`6,848` station-days).
- **Script:** `ml_models/fetch_open_data.py`

### 1.2 Real Citable Event Labels (`ml_models/data/events_real.csv`)
- **Access Date:** `2026-12-07`
- **Coordinate Note:** Coordinates are marked `approx_station_coords` (mapped to nearest Nilgiris monitoring station `RS01`–`RS04`) or `regional_border_approx` where exact village GPS was not published in the report.

| Date | Location | Event Type | Source Title | Source URL |
|---|---|---|---|---|
| `2019-08-08`, `2019-08-09` | Ooty (Avalanche), Coonoor, Kallar | Flood & Landslide | *Five killed in rain-related incidents; Avalanche records wettest day in Tamil Nadu* (New Indian Express, Aug 9 2019); *Hills of peril* (Mongabay India, Oct 2019) | https://www.newindianexpress.com/states/tamil-nadu/2019/Aug/09/five-killed-in-rain-related-incidents-avalanche-records-wettest-day-in-tamil-nadu-2016489.html ; https://india.mongabay.com/2019/10/hills-of-peril-southwest-monsoon-inflicts-severe-damage-in-the-nilgiris/ |
| `2023-11-09` | Kotagiri (Kunjappanai), Kallar, Coonoor | Landslide / Mudslide | *Landslide in Nilgiris due to heavy rain; holiday declared in four taluks* (The News Minute, Nov 9 2023) | https://www.thenewsminute.com/tamil-nadu/landslide-in-nilgiris-due-to-heavy-rain-holiday-declared-in-four-taluks |
| `2023-11-23` | Coonoor (Sengal Combai) | Landslide | *Tamil Nadu disaster rescue team rescues 10 people trapped in landslide at Coonoor* (Telangana Today, Nov 2023) | https://telanganatoday.com/tamil-nadu-disaster-rescue-team-rescues-10-people-trapped-in-landslide-at-coonoor |
| `2024-07-30` | Wayanad Border (adjacent Gudalur/Nilgiris) | Regional Monsoon Extreme | *2024 Wayanad landslides* (Wikipedia / Copernicus EMS reference) | https://en.wikipedia.org/wiki/2024_Wayanad_landslides |

---

## 2. Label Preference Hierarchy

1. **GSI Bhukosh / NDMA / TN SDMA** (`ml_models/data/gsi_bhukosh_nilgiris_events.csv`) — Not bundled (portal/login required at `https://bhukosh.gsi.gov.in/`).
2. **Copernicus EMS** (`ml_models/data/copernicus_ems_flood_extent.geojson`) — Not bundled (event AOI download at `https://emergency.copernicus.eu/`).
3. **Citable Public Event Records** (`ml_models/data/events_real.csv`) + **Open-Meteo 2018–2025** — **Active for Real-Data Case-Study & Year-Split Evaluation**.
4. **Synthetic Proxy Dataset** (`ml_models/nilgiris_landslide_dataset.xlsx`) — **Retained as labelled `SYNTHETIC FALLBACK` benchmark** for 12-feature spatial `GroupKFold` and 92-day station ablation.

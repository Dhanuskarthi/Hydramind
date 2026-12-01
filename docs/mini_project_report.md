# HydraMind — Final-Year Mini Project Report

## 1. Abstract (~150 Words)

Monsoon-induced flash floods and slope failures in mountainous districts such as The Nilgiris (Tamil Nadu) develop rapidly, often outpacing coarse regional weather bulletins. **HydraMind** is an open-data, full-stack disaster risk mapping research prototype built with **FastAPI**, **React/Leaflet**, **XGBoost**, and **Keras LSTM**. The system ingests static geospatial layers—OpenStreetMap hydrology/infrastructure and SRTM Digital Elevation Models—onto an adaptive spatial vector grid (150 m target cell size, scaled dynamically for memory safety) and persists them to disk. At inference time, live Open-Meteo rainfall and soil-moisture data are combined with a dual-stream ensemble: an **LSTM temporal rainfall-trend component** (weight `0.35`) and an **XGBoost spatial susceptibility classifier** (weight `0.65`) trained on 12 shared hydrological, terrain, and soil features. Under 4-fold spatial `GroupKFold` validation on synthetic Nilgiris proxy labels, XGBoost achieves `ROC-AUC = 0.846` and `PR-AUC = 0.669`, while the `0.35/0.65` ensemble improves held-out ablation `F1` to `0.552`.

---

## 2. Problem Statement & Objectives

### Problem Statement
Conventional flood advisories operate at coarse district or river-basin scales ($10\text{–}50\text{ km}$), lack interactive terrain-level simulation for local responders, and often obscure model fallbacks or synthetic data provenance. In steep Western Ghats corridors (e.g., Coonoor, Kallar, Kotagiri, Ooty spanning $300\text{–}2,637\text{ m}$ elevation), responders need an interpretable, honest, low-memory prototype that fuses terrain susceptibility with short-term rainfall trends.

### Objectives
1. Build a unified spatial grid pipeline combining OpenStreetMap, SRTM DEM, SoilGrids, and Open-Meteo telemetry.
2. Implement a shared-schema dual-stream ensemble (**LSTM + XGBoost**, with optional **U-Net** hook) that runs within Render's 512 MB free-tier RAM limit.
3. Evaluate models honestly using spatial `GroupKFold` splits, ablation studies, calibration bins, and TreeSHAP feature importance.
4. Enforce strict data-honesty guardrails: live model status (`/api/v1/model-status`), persistent `DEMO / SAMPLE DATA` banners, IST data-age indicators, authenticated/rate-limited alert drafting, and explicit research-prototype disclaimers.

---

## 3. Literature Survey

| # | Source / Authors | Year | Focus & Method | Key Takeaway / Gap Addressed |
|---|---|---|---|---|
| 1 | Hochreiter & Schmidhuber | 1997 | Long Short-Term Memory (LSTM) | Captures multi-day rainfall accumulation and vanishing-gradient temporal dependencies. |
| 2 | Ronneberger, Fischer & Brox | 2015 | U-Net Convolutional Networks | Biomedical/satellite pixel-level segmentation; inspires HydraMind's optional Sentinel-1 flood mask hook. |
| 3 | Chen & Guestrin | 2016 | XGBoost (Gradient Boosted Trees) | Fast, regularized tabular classifier with exact TreeSHAP interpretability for GIS grid cells. |
| 4 | Twele et al. | 2016 | Sentinel-1 SAR Automated Flood Mapping | Demonstrates all-weather C-band SAR inundation mapping; highlights why 2009 events predate Sentinel-1 (2014). |
| 5 | Nevo et al. (Google Flood Hub) | 2022 | Operational Riverine Flood Forecasting (*HESS*) | Combines LSTM hydrologic models with inundation models; requires dense gauge networks unavailable in many hill districts. |
| 6 | Geological Survey of India (GSI) | Ongoing | Bhukosh & Bhusanket Landslide Inventories | Official susceptibility mapping and landslide inventory standards for The Nilgiris. |
| 7 | India Meteorological Department (IMD) | Ongoing | Heavy Rainfall Thresholds (`>= 64.5 mm/24h`) | Standard national operational trigger used as HydraMind's ablation baseline. |
| 8 | Poggio et al. (ISRIC SoilGrids) | 2021 | Global 250 m Soil Property Maps (*SOIL*) | Provides open clay/sand/permeability estimates used in runoff infiltration scoring. |
| 9 | Boeing (OSMnx) | 2017 | Street & Hydrological Network Extraction | Enables programmatic OpenStreetMap river, drain, road, hospital, and shelter queries. |

---

## 4. Existing vs Proposed System

| Aspect | Existing Baseline (IMD / Static GIS) | Proposed System (HydraMind Prototype) |
|---|---|---|
| Spatial Granularity | District / basin bulletins ($10\text{–}50\text{ km}$) | Adaptive vector grid ($150\text{ m}$ target, capped at 1,600 cells) |
| Modeling Approach | Single rainfall threshold (`>= 64.5 mm`) | Late-fusion ensemble: `0.35 * LSTM + 0.65 * XGBoost` |
| Scenario Testing | Static reports only | Interactive `POST /api/v1/predict/custom` what-if simulator |
| Observability & Honesty | Silent fallbacks or unlabelled mock data | `/api/v1/model-status` footer, `DEMO` banner, IST data age, `source` tags |
| Cloud Footprint | Heavy GPU/TF stacks ($>1\text{ GB}$ RAM) | Lightweight `h5py` + NumPy `.keras` loader + disk grid cache ($<512\text{ MB}$) |

---

## 5. System Architecture, Data-Flow & Sequence Diagrams

### Architecture
```mermaid
flowchart LR
    OSM["OpenStreetMap / SRTM DEM / SoilGrids"] --> Cache["Disk Grid Cache (GeoJSON)"]
    Cache --> Predict["FastAPI /api/v1/predict"]
    Weather["Open-Meteo Live Weather"] --> Predict
    Predict --> LSTM["LSTM (NumPy/h5py, 0.35)"]
    Predict --> XGB["XGBoost (12 features, 0.65)"]
    LSTM --> Fusion["FloodRiskFusion & DecisionEngine"]
    XGB --> Fusion
    Fusion --> UI["React + Leaflet Dashboard"]
```

### Sequence Diagram (`POST /api/v1/predict`)
```mermaid
sequenceDiagram
    participant U as React Dashboard
    participant A as FastAPI Router
    participant C as Disk Grid Cache
    participant W as Open-Meteo API
    participant M as LSTM + XGBoost

    U->>A: POST /api/v1/predict?district_name=Nilgiris
    A->>C: load_static_grid("Nilgiris")
    alt Cache Hit
        C-->>A: static GeoDataFrame + bounds
    else Cache Miss
        A->>C: fetch OSM + DEM, build grid, save_static_grid()
    end
    A->>W: get_forecast(center_lat, center_lon)
    W-->>A: 7-day hourly rain + soil moisture
    A->>M: lstm.predict_simple() & xgb_predictor.predict_proba(12 cols)
    M-->>A: cell flood_probability & risk_level
    A-->>U: GeoJSON + severity + alerts + metadata
```

---

## 6. Module Description

- **`backend/app/ai/features.py`**: Single source of truth for the 12 `FEATURE_COLUMNS` shared across training and inference.
- **`backend/app/ai/xgboost_predictor.py`**: Loads `backend/models/flood_susceptibility.json` via `settings.MODEL_DIR` and exposes `.status` (`loaded` | `fallback`).
- **`backend/app/ai/lstm_forecaster.py`**: Loads `flood_risk_lstm.keras` + `feature_scaler.joblib` and runs exact LSTM(32) $\rightarrow$ LSTM(16) $\rightarrow$ Dense(8) $\rightarrow$ Dense(1) inference in pure NumPy/`h5py` (no TensorFlow runtime needed).
- **`backend/app/ai/unet_segmentor.py`**: Optional PyTorch U-Net hook (`fallback` when `unet.pt` is absent).
- **`backend/app/utils/grid.py` & `grid_cache.py`**: Adaptive vector grid builder (capped at 1,600 cells) and persistent GeoJSON disk cache.
- **`backend/app/routers/`**: `predict.py` (`/predict`, `/predict/custom`, `/model-status`), `risk.py`, `alerts.py` (authenticated + rate-limited drafting), `historical.py` (illustrative overlays), `villages.py`, `evacuation.py`.
- **`frontend/src/`**: `App.jsx` (instant baseline + 10-min live refresh), `MapView.jsx` (command header, safety/demo banner, model-status footer), `RiskHeatmap.jsx`, `PrecisionLegend.jsx`, `RiskSummaryModal.jsx`, `AIPredictorModal.jsx`.

---

## 7. Dataset Description & Provenance

| Source | Type | Provenance / Limitations |
|---|---|---|
| `ml_models/nilgiris_landslide_dataset.xlsx` | Synthetic / Illustrative | Explicitly marked in its `README` sheet as synthetic template data for Coonoor, Kotagiri, Kallar, Ooty. |
| `ml_models/xgb_training_data.csv` | Derived Proxy Dataset | 2,018 rows generated by `ml_models/evaluate_and_train.py` across 300–2,637 m Nilgiris elevation zones + 18 inventory points. |
| Open-Meteo / RainViewer / SoilGrids / OSM / SRTM | Live Open APIs | Real-time weather, hydrology, elevation, and soil inputs at inference time. |

---

## 8. Model Training & Evaluation Summary

All figures are reproduced by `ml_models/evaluate_and_train.py` and recorded in [`docs/metrics.md`](metrics.md):
- **XGBoost 4-Fold Spatial `GroupKFold`** (`Kallar`, `Coonoor`, `Kotagiri`, `Ooty`):
  - `Precision = 0.685`, `Recall = 0.517`, `F1 = 0.590`, `ROC-AUC = 0.846`, `PR-AUC = 0.669`, `Brier = 0.1119`.
- **Top TreeSHAP Features**: `rainfall_current_rainfall_mm` (`1.5345`), `elevation_m` (`0.9530`), `dist_to_river_m` (`0.7563`), `rainfall_soil_moisture_pct` (`0.4012`), `slope_deg` (`0.3901`).
- **Ablation (`n = 76` held-out sequences, 11 positives)**:
  - IMD Threshold (`>= 64.5 mm`): `F1 = 0.429`
  - LSTM Only: `F1 = 0.286`, `ROC-AUC = 0.663` (repositioned as temporal trend signal)
  - XGBoost Only: `F1 = 0.529`, `ROC-AUC = 0.884`
  - **Ensemble (`0.35 LSTM + 0.65 XGBoost`)**: `F1 = 0.552`, `ROC-AUC = 0.913`, `PR-AUC = 0.772`
- **Measured CPU Latency**: LSTM `1.23 ms`, XGBoost (1 cell) `3.21 ms`, XGBoost (500 cells) `4.27 ms`.

---

## 9. Testing Chapter

All 9 automated tests in `backend/tests/test_hydramind.py` passed (`9/9`):

| Test ID | Test Name | Verification Target | Observed Result |
|---|---|---|---|
| TC-01 | `test_risk_thresholds_ordered` | `MINIMAL < LOW < MEDIUM < HIGH < CRITICAL` | PASS |
| TC-02 | `test_create_grid_respects_max_cells` | Adaptive scaling keeps grid $\le 450$ cells | PASS |
| TC-03 | `test_grid_cache_roundtrip` | GeoJSON + meta save/load integrity | PASS |
| TC-04 | `test_models_load_and_feature_schema` | 12-col schema + XGBoost/LSTM load | PASS |
| TC-05 | `test_health_and_model_status` | `/health` ok & `/model-status` reports `loaded` | PASS |
| TC-06 | `test_predict_custom_schema_and_boundaries` | Rejects negative rain; returns `source` & indicative note | PASS |
| TC-07 | `test_alerts_auth_and_rate_limit` | 401 on bad key, `drafted` on valid key, 429 on 6th req | PASS |
| TC-08 | `test_historical_2009_sensor_and_illustrative_flag` | 2009 uses Cartosat-1 (not Sentinel-1) + `illustrative` | PASS |
| TC-09 | `test_osm_never_substitutes_other_city` | Returns `None` on failed non-Nilgiris OSM lookup | PASS |

---

## 10. Screenshots

*Capture and attach screenshots from the running app under `docs/screenshots/` before final submission:*
1. `docs/screenshots/01_map_demo_banner.png` — Main Nilgiris map with `DEMO / SAMPLE DATA` banner and model-status footer.
2. `docs/screenshots/02_ai_predictor.png` — Custom Scenario Predictor modal showing backend `source` and indicative estimates.
3. `docs/screenshots/03_risk_summary.png` — District Risk Summary modal.

---

## 11. Limitations, Future Scope & References

### Limitations
- Current training labels are synthetic/illustrative proxies; field accuracy is unverified against observed GSI/NDMA flood events.
- `unet.pt` is not trained/included yet (`unet: fallback`).
- Alert drafting stores drafts in memory without live SMS/WhatsApp/siren dispatch.
- `citizen_app/` is an unconnected Flutter starter template.

### Future Scope
- Join verified GSI Bhukosh landslide points and Sentinel-1 SAR water masks.
- Persist grids and predictions in PostgreSQL/PostGIS (`database/schema.sql`).
- Integrate Twilio/FCM alert dispatch and connect the Flutter citizen app.

### References
1. Hochreiter, S., & Schmidhuber, J. (1997). Long Short-Term Memory. *Neural Computation*, 9(8), 1735–1780.
2. Chen, T., & Guestrin, C. (2016). XGBoost: A Scalable Tree Boosting System. *KDD '16*, 785–794.
3. Ronneberger, O., Fischer, P., & Brox, T. (2015). U-Net: Convolutional Networks for Biomedical Image Segmentation. *MICCAI*.
4. Nevo, S., et al. (2022). Flood forecasting with machine learning models in an operational framework. *HESS*, 26, 4013–4032.
5. Twele, A., et al. (2016). Sentinel-1-based flood mapping: a fully automated processing chain. *Int. J. Remote Sensing*, 37(13).
6. Poggio, L., et al. (2021). SoilGrids 2.0: producing soil information for the globe. *SOIL*, 7, 217–240.
7. ISRO Bhuvan (`https://bhuvan.nrsc.gov.in/`) & GSI Bhukosh (`https://bhukosh.gsi.gov.in/`).
8. Open-Meteo Historical & Forecast API (`https://open-meteo.com/`).

# HydraMind — Final-Year Mini Project Report

## 1. Abstract (~150 Words)

Monsoon-induced flash floods and slope failures in mountainous districts such as The Nilgiris (Tamil Nadu) develop rapidly, often outpacing coarse regional weather bulletins. **HydraMind** is an open-data, full-stack disaster risk mapping research prototype built with **FastAPI**, **React/Leaflet**, **XGBoost**, and **Keras LSTM**. The system ingests static geospatial layers—OpenStreetMap hydrology/infrastructure and SRTM Digital Elevation Models—onto an adaptive spatial vector grid (150 m target cell size, scaled dynamically for memory safety) and persists them to disk. At inference time, live Open-Meteo rainfall and soil-moisture data are combined with a dual-stream architecture whose weights are loaded from `models/ensemble_weights.json` (`w_lstm = 0.00, w_xgb = 1.00`, selected on validation only; LSTM is surfaced as an informational `temporal_trend` signal, while XGBoost is Platt-calibrated and evaluated alongside non-rule Logistic Regression and Random Forest baselines). Under 4-fold spatial `GroupKFold` validation on synthetic Nilgiris proxy labels (`SYNTHETIC FALLBACK`), XGBoost achieves `ROC-AUC = 0.846 [0.826, 0.867]` and `F1 = 0.590 [0.546, 0.632]`.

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
| 10 | Lundberg et al. / Platt | 2020 / 1999 | TreeSHAP & Platt Probability Calibration | Exact per-cell feature attribution (`pred_contribs`) and post-hoc sigmoid calibration of tree probabilities. |

---

## 4. Existing vs Proposed System

| Aspect | Existing Baseline (IMD / Static GIS) | Proposed System (HydraMind Prototype) |
|---|---|---|
| Spatial Granularity | District / basin bulletins ($10\text{–}50\text{ km}$) | Adaptive vector grid ($150\text{ m}$ target, capped at 1,600 cells) |
| Modeling Approach | Single rainfall threshold (`>= 64.5 mm`) | Validation-selected ensemble (`w_lstm = 0.00, w_xgb = 1.00`, Platt-calibrated XGBoost + informational LSTM `temporal_trend`) |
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
    Predict --> LSTM["LSTM (NumPy/h5py, informational trend)"]
    Predict --> XGB["XGBoost (12 features, w=1.00, Platt-calibrated)"]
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
- **`frontend/src/`**: `App.jsx` (instant baseline + 10-min live refresh) and `frontend/src/components/`: `MapView.jsx`, `LeftLayersPanel.jsx`, `DetailsDrawer.jsx`, `AboutModal.jsx`, `RiskHeatmap.jsx`, `RiskSummaryModal.jsx`, `AlertPanel.jsx`, `AIPredictorModal.jsx`, `SatelliteArchiveModal.jsx`, `SatelliteMetadataCard.jsx`, `SatellitePolygonLayer.jsx`, `OSMInfrastructureLayer.jsx`, `WindParticleLayer.jsx`.

---

## 7. Dataset Description & Provenance

| Source | Type | Provenance / Limitations |
|---|---|---|
| `ml_models/nilgiris_landslide_dataset.xlsx` | Synthetic / Illustrative | Explicitly marked in its `README` sheet as synthetic template data for Coonoor, Kotagiri, Kallar, Ooty. |
| `ml_models/xgb_training_data.csv` | Derived Proxy Dataset | 2,018 rows generated by `ml_models/evaluate_and_train.py` across 300–2,637 m Nilgiris elevation zones + 18 inventory points. |
| Open-Meteo / RainViewer / SoilGrids / OSM / SRTM | Live Open APIs | Real-time weather, hydrology, elevation, and soil inputs at inference time. |

---

## 8. Model Training & Evaluation Summary

All figures are reproduced by `ml_models/evaluate_and_train.py` and recorded in [`docs/metrics.md`](metrics.md) (**Label Provenance:** `SYNTHETIC FALLBACK`):
- **Spatial 4-Fold `GroupKFold`** (`Kallar`, `Coonoor`, `Kotagiri`, `Ooty`, `n = 2,018`, 1000x bootstrap 95% CIs):
  - `Logistic Regression (rain+soil)`: `F1 = 0.551 [0.512, 0.587]`, `ROC-AUC = 0.794 [0.766, 0.819]`, `PR-AUC = 0.605`
  - `Logistic Regression (12 features)`: `F1 = 0.611 [0.575, 0.646]`, `ROC-AUC = 0.889 [0.871, 0.904]`, `PR-AUC = 0.726`
  - `Random Forest (12 features)`: `F1 = 0.562 [0.514, 0.603]`, `ROC-AUC = 0.845 [0.823, 0.865]`, `PR-AUC = 0.676`
  - `XGBoost (12 features)`: `Precision = 0.685`, `Recall = 0.517`, `F1 = 0.590 [0.546, 0.632]`, `ROC-AUC = 0.846 [0.826, 0.867]`, `PR-AUC = 0.669`, `Brier = 0.1119`
- **Top TreeSHAP Features**: `rainfall_current_rainfall_mm` (`1.5345`), `elevation_m` (`0.9530`), `dist_to_river_m` (`0.7563`), `rainfall_soil_moisture_pct` (`0.4012`), `slope_deg` (`0.3901`).
- **Temporal + Station-Attribute Ablation** (`Train Jun 1–Jul 25`, `Val Jul 26–Aug 12`, `Test Aug 13–Aug 31`, `n = 76` test, 11 positives; real station `Elevation_m` only, unknown terrain dropped):
  - `Logistic Regression (rain+soil)`: `F1 = 0.900 [0.737, 1.000]`, `ROC-AUC = 0.985 [0.947, 1.000]`
  - `Random Forest (rain+soil+elev)`: `F1 = 0.842 [0.615, 1.000]`, `ROC-AUC = 0.997 [0.988, 1.000]`
  - `LSTM Only`: `F1 = 0.286 [0.000, 0.516]`, `ROC-AUC = 0.663 [0.469, 0.831]`
  - `XGBoost (rain+soil+elev)`: `F1 = 0.842 [0.615, 1.000]`, `ROC-AUC = 0.945 [0.872, 1.000]`
  - **Val-Selected Ensemble (`0.00 LSTM + 1.00 XGB`)**: `F1 = 0.842 [0.615, 1.000]`, `ROC-AUC = 0.945 [0.872, 1.000]`
- **Real vs Synthetic Evaluation (`Open-Meteo 2018–2025` + `events_real.csv`, `6,848` raw days → `6,624` sequences, `3` verified in-district events)**:
  - Year-split (`Train 2018–2022` `2` pos, `Val 2023` `1` pos, `Test 2024–2025` `0` pos; Wayanad 2024 excluded as `out_of_district`): `insufficient positives` (`< 5` positives) for headline F1/ROC-AUC.
  - Real-data split (`6,624` sequences, `2` verified `yes` positives; `partial` `2019-08-08 Ooty` & `out_of_district` Wayanad 2024 excluded): In-sample `2019-08-09 Ooty` (`train`, `9.80 mm` rain, `0.9933` prob, `100.0%` memorisation check); Out-of-sample `2023-11-23 Coonoor` (`val`, `17.80 mm` rain, `0.0006` prob, `93.4%` percentile — 1 held-out event, too few to draw a conclusion).
- **Measured CPU Latency**: LSTM `1.12 ms`, XGBoost (1 cell) `2.63 ms`, XGBoost (500 cells) `3.45 ms`.

---

## 9. Testing Chapter

All **23 backend tests** (`backend/tests/test_hydramind.py` and `test_lstm_parity.py`) and **3 frontend tests** (`frontend/tests/*.test.mjs`) passed after Phase C:

| Test ID | Test Name | Verification Target | Observed Result |
|---|---|---|---|
| TC-01 | `test_risk_thresholds_ordered` | `MINIMAL < LOW < MEDIUM < HIGH < CRITICAL` | PASS |
| TC-02 | `test_create_grid_respects_max_cells` | Adaptive scaling keeps grid $\le 450$ cells | PASS |
| TC-03 | `test_grid_cache_roundtrip` | GeoJSON + meta save/load integrity | PASS |
| TC-04 | `test_models_load_and_feature_schema` | 12-col schema + XGBoost/LSTM load | PASS |
| TC-05 | `test_health_and_model_status` | `/health` ok & `/model-status` reports `loaded` | PASS |
| TC-06 | `test_predict_custom_schema_and_boundaries` | Rejects negative rain; returns `source` & indicative note | PASS |
| TC-07 | `test_alerts_auth_and_rate_limit` | 401 on bad key, `draft` on valid key, dedup, 429 on 6th req | PASS |
| TC-08 | `test_historical_2009_sensor_and_illustrative_flag` | 2009 uses Cartosat-1 (not Sentinel-1) + `illustrative` | PASS |
| TC-09 | `test_osm_never_substitutes_other_city` | Returns `None` on failed non-Nilgiris OSM lookup | PASS |
| TC-10 | `test_lstm_numpy_matches_committed_keras_fixture` + live TF | NumPy/h5py matches Keras within `1e-4` (`4.17e-07` measured) | PASS |
| TC-11 | `test_phase_c_calibration_shap_and_confidence` | Platt calibration, top-3 TreeSHAP drivers, confidence tags | PASS |
| TC-12 | `test_phase_c_history_districts_and_alert_workflow` | SQLite history log, Wayanad/Chennai support, 400 unsupported, alert reject+audit | PASS |
| TC-13 | `test_phase_c_security_headers_and_size_limit` | Security headers (`nosniff`, `DENY`) + `413` on `> 2 MB` payload | PASS |

---

## 10. Screenshots

Playwright before/after screenshots across desktop (`1440×900` light & dark), tablet (`1024×768`), and mobile (`390×844`) plus live Vercel verification are documented in `docs/screenshots/README_round6.md`:
1. `docs/screenshots/round6_after_1440_light.png` & `docs/screenshots/round6_after_1440_dark.png` — Calm full-bleed map with one slim top bar, collapsible left layers/legend panel, theme toggle, and one-line disclaimer footer + **How this was trained & limits**.
2. `docs/screenshots/round6_after_1440_layers_popover.png` — Expanded 5-step colour-blind-safe legend and **Details & Data Provenance** popover (`0.00 LSTM / 1.00 XGBoost`, U-Net disabled, Retry button).
3. `docs/screenshots/round6_after_1024.png` & `docs/screenshots/round6_after_390.png` — Responsive tablet and phone (`390×844`, `scrollWidth = 390`) layouts with `0` `axe-core` violations.
4. `docs/screenshots/live_vercel_round6_p2.png` — Live Vercel deployment probe (`0` console errors, `0` failed HTTP responses).

---

## 11. Limitations, Future Scope & References

### Limitations
- **Label Provenance (`ml_models/DATA_SOURCES.md`):** Training and evaluation labels are synthetic/rule-derived proxies (`SYNTHETIC FALLBACK`) because GSI Bhukosh and Copernicus EMS event files are not bundled; field accuracy is unverified against observed disasters.
- **Spatial & Temporal Extent:** Synthetic station workbook covers 4 Nilgiris stations (`RS01`–`RS04`) over June–August 2024 (`368` rows, `76` test sequences); the real Open-Meteo archive covers `2018–2025` Jun–Dec (`6,848` raw days → `6,624` 7-day sequences, `2` verified `yes` in-district events; `partial` and `out_of_district` excluded). 9 spatial terrain features are unavailable at station points and dropped from the station ablation.
- **U-Net & Dispatch:** `unet.pt` is absent (`unet: fallback`); alert workflow persists to SQLite with approve/reject/audit log, while external SMS/WhatsApp dispatch remains behind `ENABLE_ALERT_DISPATCH=false`.
- **Ephemeral Render Storage (Free-Tier Trade-Off):** On Render's free tier, prediction history and drafted alerts live on ephemeral disk and reset on every redeploy or container restart (`storage_mode: "ephemeral"` in `/health`). This is an intentional free-tier trade-off rather than a bug (see `docs/DEPLOY_RENDER.md`).
- **No Operational Validation:** Not validated against official IMD/NDMA warnings; prototype only.

### Future Scope
- Join verified GSI Bhukosh landslide points and Copernicus EMS Sentinel-1 water masks (`ml_models/data/`).
- Enable PostgreSQL/PostGIS persistence (`database/schema.sql`) for multi-year monitoring datasets.
- Wire a live SMS/FCM provider into `dispatch_provider_stub` after operational pilot sign-off.

### References
1. Hochreiter, S., & Schmidhuber, J. (1997). Long Short-Term Memory. *Neural Computation*, 9(8), 1735–1780.
2. Chen, T., & Guestrin, C. (2016). XGBoost: A Scalable Tree Boosting System. *KDD '16*, 785–794.
3. Ronneberger, O., Fischer, P., & Brox, T. (2015). U-Net: Convolutional Networks for Biomedical Image Segmentation. *MICCAI*.
4. Nevo, S., et al. (2022). Flood forecasting with machine learning models in an operational framework. *HESS*, 26, 4013–4032.
5. Twele, A., et al. (2016). Sentinel-1-based flood mapping: a fully automated processing chain. *Int. J. Remote Sensing*, 37(13).
6. Poggio, L., et al. (2021). SoilGrids 2.0: producing soil information for the globe. *SOIL*, 7, 217–240.
7. Lundberg, S. M., et al. (2020). From local explanations to global understanding with explainable AI for trees. *Nature Machine Intelligence*, 2, 56–67.
8. Platt, J. (1999). Probabilistic outputs for support vector machines and comparisons to regularized likelihood methods. *Advances in Large Margin Classifiers*.
9. ISRO Bhuvan (`https://bhuvan.nrsc.gov.in/`) & GSI Bhukosh (`https://bhukosh.gsi.gov.in/`).
10. Open-Meteo Historical & Forecast API (`https://open-meteo.com/`).

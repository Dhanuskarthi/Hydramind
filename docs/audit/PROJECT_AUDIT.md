# HydraMind — Complete Repository Audit (`PROJECT_AUDIT.md`)

**Audit Date**: 2026-12-03  
**Repository**: `https://github.com/Dhanuskarthi/Hydramind`  
**Scope**: Full-stack inspection of `backend/`, `frontend/`, `ml_models/`, `database/`, `data_processing/`, `citizen_app/`, `.github/workflows/`, and root deployment files.

---

## 1. Architecture & Component Inventory

| Area | Key Paths | Technology | Current State |
|---|---|---|---|
| **Backend API** | `backend/app/main.py`, `backend/app/routers/*.py` | FastAPI 0.111, Uvicorn, Pydantic v2 | Operational REST API serving `/health`, `/api/v1/risk-map`, `/predict`, `/predict/custom`, `/model-status`, `/alerts`, `/villages`, `/evacuation-route`, `/historical-satellites`, `/current-conditions`, `/infrastructure-risk`, plus static React SPA. |
| **AI / ML Inference** | `backend/app/ai/{features,xgboost_predictor,lstm_forecaster,unet_segmentor}.py`, `backend/models/` | XGBoost 2.0.3, `h5py`+NumPy `.keras` loader, optional PyTorch U-Net | XGBoost (`flood_susceptibility.json`) and Keras LSTM (`flood_risk_lstm.keras` + `feature_scaler.joblib`) load cleanly; U-Net (`unet.pt`) is absent and runs in `fallback` mode. |
| **ML Training & Eval** | `ml_models/{evaluate_and_train,train_susceptibility,train_flood_lstm,train_unet,generate_xgb_training_data}.py`, `nilgiris_landslide_dataset.xlsx` | Scikit-Learn, XGBoost, Keras | `evaluate_and_train.py` runs 4-fold spatial `GroupKFold`, TreeSHAP, and ablation on synthetic Nilgiris proxy labels; real GSI/NDMA/Sentinel-1 training data is not yet integrated. |
| **Data Ingestion** | `backend/app/services/{rainfall_service,osm_service,dem_service,soil_service}.py` | `aiohttp`, `requests`, `osmnx`, `rasterio` | Live Open-Meteo, RainViewer, OSM, OpenTopography SRTM, and SoilGrids integrations exist with graceful fallbacks, but several timestamp/bounds/unit issues remain (see `BUG_REPORT.md`). |
| **GIS & Decision** | `backend/app/gis/flood_risk_fusion.py`, `backend/app/services/{risk_engine,decision_engine}.py`, `backend/app/utils/{grid,grid_cache}.py` | GeoPandas, Shapely, Rasterio | Adaptive vector grid (`max_cells=1600`) + disk GeoJSON cache work; `DecisionEngine.compute_rescue_priorities` uses placeholder `0.75`, and `evacuation_route` uses Euclidean distance on demo shelters. |
| **Frontend Dashboard** | `frontend/src/{App,main,styles}.*`, `frontend/src/components/*.jsx`, `frontend/src/services/*.js` | React 18, Vite 5, Leaflet | Interactive dark-mode map, demo/live safety banner, model-status footer, Risk Summary & AI Predictor modals; `weatherData.js` and `LiveEvacuationPanel.jsx` still call Open-Meteo directly with synthetic fallbacks. |
| **Citizen Mobile App** | `citizen_app/lib/main.dart`, `citizen_app/pubspec.yaml` | Flutter (`flutter_map`, `geolocator`) | Standalone UI with hardcoded Nilgiris coordinates (`11.4064, 76.6932`) and a 4-second `Timer` setting `_riskLevel = "CRITICAL_RISK"` — **not connected** to the backend API. |
| **Database & Schema** | `database/schema.sql` | PostgreSQL + PostGIS | Defines 8 tables (`rainfall`, `villages`, `rivers`, `roads`, `hospitals`, `flood_predictions`, `alerts`, `shelters`), but **no backend module connects to PostgreSQL**; all runtime state is in-memory or GeoJSON disk cache. |
| **Background Worker** | `backend/celery_worker.py` | Celery + Redis | Defined for `run_prediction_pipeline` and `refresh_rainfall_cache`, not invoked by FastAPI endpoints; `main.py` runs a single-process `asyncio` refresh loop. |
| **Deployment & CI** | `backend/Dockerfile`, `frontend/Dockerfile`, `docker-compose.yml`, `vercel.json`, `.github/workflows/ci.yml` | Docker, Render, Vercel, GitHub Actions | CI runs `ruff`, `py_compile`, `pytest`, and `npm run build`; `docker-compose.yml` has hardcoded `POSTGRES_PASSWORD: hydramind` and no container healthchecks. |

---

## 2. Critical Findings Summary

1. **Unbounded / Incomplete Prediction Cache Keys (`backend/app/routers/predict.py`)**: `cache_key = f"{district_name.strip().lower()}_{include_unet}"` ignores `satellite_image` content, and `_PREDICT_CACHE` / `_RISK_CACHE` have no max-size eviction (unbounded memory growth on Render 512 MB tier).
2. **Open-Meteo Hourly Indexing Bug (`backend/app/services/rainfall_service.py` & `predict.py`)**: `get_forecast` requests `past_days=7, forecast_days=2`, so `hourly.precipitation[0:24]` is **7 days in the past**, not the next 24h forecast; `predict.py` slices `[-7:]` complete days which mixes **future forecast days** into "past 7 days" LSTM input.
3. **Soil Service Silent `None` Defaults & Rainfall Fallback Units (`soil_service.py`, `rainfall_service.py`)**: `rainfall_service.py` uses deprecated `datetime.utcfromtimestamp()` (naive UTC); `SoilService` returns `None` values without a `data_quality` / `available` flag.
4. **Placeholder Decision & Evacuation Logic (`decision_engine.py`, `evacuation.py`, `villages.py`)**: `compute_rescue_priorities` hardcodes `flood_probability: 0.75`; `/evacuation-route` uses 2 hardcoded `demo_shelters` and straight-line distance without road/flood avoidance; `/villages/{district}` returns hardcoded `_VILLAGES` and falls back to Nilgiris for unknown districts.
5. **Database Disconnected & Incomplete (`database/schema.sql`)**: Missing `users`, `districts`, `river_level_observations`, `flood_events`, `satellite_observations`, `inundation_polygons`, `evacuation_routes`, `model_versions`, `audit_logs`, and no SQLAlchemy/asyncpg persistence layer.
6. **Security & Hygiene**: `frontend/.env.production` is tracked in Git; `docker-compose.yml` hardcodes `POSTGRES_PASSWORD: hydramind`; `ALLOWED_ORIGINS` defaults to `http://localhost:3000` only; `/predict` accepts arbitrary `satellite_image` nested lists with no size limit (DoS/OOM risk).
7. **Citizen App Disconnected (`citizen_app/lib/main.dart`)**: Simulates GPS location and critical flood alert after a 4s timer without backend integration.

# HydraMind — Implementation Status Matrix (`IMPLEMENTATION_STATUS.md`)

**Classification Legend**:
- **Fully implemented**: Code complete, wired end-to-end, verified by tests.
- **Partially implemented**: Working core, but missing persistence, validation, or real data source.
- **Placeholder/demo**: Hardcoded/illustrative data or simulated timer logic.
- **Not implemented**: Documented or planned, no runtime implementation.
- **Broken**: Contains an active logic or runtime bug.

| Feature / Module | File Path | Status | Evidence / Notes |
|---|---|---|---|
| Health & Model Status API | `backend/app/main.py`, `backend/app/routers/predict.py` | **Fully implemented** | `/health` and `/api/v1/model-status` tested and verified. |
| XGBoost Spatial Inference (12 features) | `backend/app/ai/xgboost_predictor.py`, `features.py` | **Partially implemented** | Model loads and scores 12 features, but trained on synthetic Nilgiris proxy labels (`docs/metrics.md`). |
| LSTM Temporal Rainfall Component | `backend/app/ai/lstm_forecaster.py` | **Partially implemented** | Loads `.keras` weights via `h5py`+NumPy (`1.23 ms`), but `predict.py` feeds mixed past+forecast days and test F1 is `0.286`. |
| U-Net Satellite Segmentation | `backend/app/ai/unet_segmentor.py` | **Not implemented** (runtime artifact absent) | Only architecture/loader exists; `unet.pt` is absent so it always returns an empty mask (`fallback`). |
| Open-Meteo Forecast & RainViewer | `backend/app/services/rainfall_service.py` | **Broken** (indexing bug) | `rainfall_1hr_mm` / `rainfall_24hr_mm` slice `precip_series[0:24]` from `past_days=7` (7 days ago instead of current/next 24h). |
| OpenStreetMap Hydrology & Infra | `backend/app/services/osm_service.py` | **Partially implemented** | Overpass timeout + non-Nilgiris `None` check work; no `data_quality` metadata on partial layer failures. |
| SRTM DEM Terrain Service | `backend/app/services/dem_service.py` | **Partially implemented** | Requires `OPENTOPOGRAPHY_API_KEY`; writes temp `.tif` without explicit cleanup (`delete=False`). |
| SoilGrids Soil Service | `backend/app/services/soil_service.py` | **Partially implemented** | Queries ISRIC REST API; returns `None` fields on failure without `available` status flag. |
| Adaptive Grid & Disk Cache | `backend/app/utils/{grid,grid_cache}.py` | **Fully implemented** | Tested with `test_create_grid_respects_max_cells` and `test_grid_cache_roundtrip`. |
| Custom Scenario Simulator (`/predict/custom`) | `backend/app/routers/predict.py`, `AIPredictorModal.jsx` | **Partially implemented** | Real XGBoost+LSTM inference works; inundation depth & surge time are empirical indicative formulas. |
| Rescue Priority Ranking | `backend/app/services/decision_engine.py` | **Placeholder/demo** | `compute_rescue_priorities` hardcodes `"flood_probability": 0.75` for every village. |
| Evacuation Routing (`/evacuation-route`) | `backend/app/routers/evacuation.py`, `decision_engine.py` | **Placeholder/demo** | Uses 2 hardcoded `demo_shelters` and straight-line distance (no road network or flood-road avoidance). |
| Village Risk Summary (`/villages/{d}`) | `backend/app/routers/villages.py` | **Placeholder/demo** | Hardcoded `_VILLAGES` dictionary; unknown districts silently return Nilgiris villages. |
| Alert Drafting (`/alerts/send`) | `backend/app/routers/alerts.py` | **Partially implemented** | `X-API-Key` auth, Pydantic validation, and rate limiting work; in-memory only, no SMS/FCM/WhatsApp dispatch. |
| Historical Satellite Archive | `backend/app/routers/historical.py` | **Placeholder/demo** | Curated metadata with hand-drawn `illustrative` GeoJSON polygons. |
| React Dashboard & Map | `frontend/src/components/*.jsx` | **Partially implemented** | Map, demo banner, model-status footer, modals work; `weatherData.js` & `LiveEvacuationPanel.jsx` have synthetic fallbacks. |
| Citizen Flutter App | `citizen_app/lib/main.dart` | **Placeholder/demo** | Simulates location and critical alert via a 4-second `Timer`; not connected to FastAPI. |
| PostgreSQL + PostGIS Persistence | `database/schema.sql` | **Not implemented** | Schema exists (missing several tables), but no DB driver/ORM/connection pool is wired in `backend/`. |
| River-Level Gauge Integration | — | **Not implemented** | No CWC / India-WRIS river gauge ingestion exists anywhere in `backend/`. |
| CI/CD & Automated Tests | `.github/workflows/ci.yml`, `backend/tests/test_hydramind.py` | **Partially implemented** | 9 backend unit tests exist; no frontend Jest/Vitest tests or ML pipeline CI tests yet. |

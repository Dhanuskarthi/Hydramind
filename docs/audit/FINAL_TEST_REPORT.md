# HydraMind — Final Test & Verification Report (`FINAL_TEST_REPORT.md`)

**Report Date**: 2026-12-03

## 1. Executed & Passed
- **Backend Unit & Contract Tests (`backend/tests/test_hydramind.py`)**: **18 / 18 PASSED**
  - Includes thresholds, adaptive `create_grid`, `grid_cache` roundtrip, 12-feature model loading, `/health`, `/model-status`, `/predict/custom`, `alerts` auth/rate-limit/dedup/approve, 2009 historical sensor, `OSMService` non-Nilgiris failure, `BoundedTTLCache`, `/villages` unknown district, `/evacuation-route` honesty flags, `DecisionEngine`, `RiskEngine` confidence, `RiverService` offline fallback, `RoadRoutingService` offline fallback, `DataQualityValidator`, and UTM `compute_flood_extent_sqkm`.
- **Frontend Node Tests (`frontend/tests/baseline_and_api.test.mjs`)**: **3 / 3 PASSED**.
- **Frontend Production Build (`npm run build`)**: **PASSED** (`99 modules transformed`).
- **ML Spatial Evaluation & Ablation (`ml_models/evaluate_and_train.py`)**: **PASSED** (`docs/metrics.md`).

## 2. Not Executed Locally (Tooling / Infrastructure Unavailable in Sandbox)
- `ruff check` / `ruff format --check` — `ruff` is not installed in `backend/venv` (runs in GitHub Actions CI).
- `flutter analyze` / `flutter test` — Flutter SDK is not installed locally (runs in GitHub Actions CI).
- Live Docker Compose + PostGIS container boot — Docker daemon is not running in this sandbox.

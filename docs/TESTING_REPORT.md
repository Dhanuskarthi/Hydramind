# HydraMind — Automated Testing Report (`TESTING_REPORT.md`)

**Execution Date**: 2026-12-03  
**Environment**: Windows 11, Python 3.9 (`backend/venv`), Node 20 / Vite 5.4.21

## 1. Backend Unit & Contract Tests (`backend/tests/test_hydramind.py`)

Executed via `backend\venv\Scripts\python.exe` — **14 / 14 PASSED**:

1. `test_risk_thresholds_ordered` — PASS
2. `test_create_grid_respects_max_cells` — PASS
3. `test_grid_cache_roundtrip` — PASS
4. `test_models_load_and_feature_schema` — PASS
5. `test_health_and_model_status` — PASS
6. `test_predict_custom_schema_and_boundaries` — PASS
7. `test_alerts_auth_and_rate_limit` — PASS
8. `test_historical_2009_sensor_and_illustrative_flag` — PASS
9. `test_osm_never_substitutes_other_city` — PASS
10. `test_bounded_ttl_cache_eviction` — PASS
11. `test_villages_unknown_district_not_faked` — PASS
12. `test_evacuation_route_honesty_flags` — PASS
13. `test_decision_engine_no_hardcoded_075` — PASS
14. `test_risk_engine_confidence_and_missing_data` — PASS

## 2. ML Evaluation & Latency Script (`ml_models/evaluate_and_train.py`)

Executed via `backend\venv\Scripts\python.exe ..\ml_models\evaluate_and_train.py`:
- XGBoost 4-fold `GroupKFold` OOF: `F1=0.590`, `ROC-AUC=0.846`, `PR-AUC=0.669`, `Brier=0.1119`.
- Temporal + Station Ablation (`n=76`, 11 positives, val-selected `0.00 / 1.00`): LogReg `F1=0.900`, RF `0.842`, XGBoost `0.842`, LSTM `0.286`.
- CPU Inference Latency: LSTM `1.23 ms`, XGBoost (1 cell) `3.21 ms`, XGBoost (500 cells) `4.27 ms`.

## 3. Frontend Production Build (`frontend/`)

Executed via `npm run build`:
- Result: `✓ 99 modules transformed.`, `✓ built in 3.18s`, exit code `0`.

## 4. Not Yet Automated (Honest Gaps)
- Frontend Vitest/Jest component tests are not implemented.
- End-to-end Docker Compose + PostGIS integration tests are not run in this environment (no Docker daemon in sandbox).

# HydraMind Final Verification Report

- **Timestamp:** `2026-12-13 22:22–22:25 IST`
- **Commit / Tag:** `main` (`v1.2-submission`)

---

## 1. Backend Lint (`ruff`)

```text
$ .\venv\Scripts\ruff.exe check app tests ..\scripts\update_test_counts.py
All checks passed!
```

---

## 2. Backend Tests (`pytest -v`)

> Locally (Python 3.9.25 with TensorFlow installed), all **33** items pass (`33 passed in 91.13s`). On CI environments without TensorFlow (`ubuntu-latest`, Python 3.11/3.12), `test_lstm_numpy_matches_live_keras_if_tf_installed` is skipped (`32 passed + 1 skipped`).

```text
collected 33 items

tests/test_docs_consistency.py::test_no_stale_ensemble_weights_in_docs PASSED [  3%]
tests/test_docs_consistency.py::test_metrics_md_numbers_match_submission_docs PASSED [  6%]
tests/test_docs_consistency.py::test_metrics_section_provenance_tags PASSED [  9%]
tests/test_docs_consistency.py::test_weights_file_provenance_and_docs_api_parity PASSED [ 12%]
tests/test_docs_consistency.py::test_no_deleted_jsx_component_references PASSED [ 15%]
tests/test_docs_consistency.py::test_no_eoc_or_command_center_in_docs PASSED [ 18%]
tests/test_docs_consistency.py::test_real_positives_count_matches_metrics_md PASSED [ 21%]
tests/test_docs_consistency.py::test_submission_checklist_matches_test_counts_json PASSED [ 24%]
tests/test_hydramind.py::test_risk_thresholds_ordered PASSED             [ 27%]
tests/test_hydramind.py::test_create_grid_respects_max_cells PASSED      [ 30%]
tests/test_hydramind.py::test_grid_cache_roundtrip PASSED                [ 33%]
tests/test_hydramind.py::test_models_load_and_feature_schema PASSED      [ 36%]
tests/test_hydramind.py::test_health_and_model_status PASSED             [ 39%]
tests/test_hydramind.py::test_predict_custom_schema_and_boundaries PASSED [ 42%]
tests/test_hydramind.py::test_alerts_auth_and_rate_limit PASSED          [ 45%]
tests/test_hydramind.py::test_historical_2009_sensor_and_illustrative_flag PASSED [ 48%]
tests/test_hydramind.py::test_osm_never_substitutes_other_city PASSED    [ 51%]
tests/test_hydramind.py::test_bounded_ttl_cache_eviction PASSED          [ 54%]
tests/test_hydramind.py::test_villages_unknown_district_not_faked PASSED [ 57%]
tests/test_hydramind.py::test_evacuation_route_honesty_flags PASSED      [ 60%]
tests/test_hydramind.py::test_decision_engine_no_hardcoded_075 PASSED    [ 63%]
tests/test_hydramind.py::test_risk_engine_confidence_and_missing_data PASSED [ 66%]
tests/test_hydramind.py::test_river_service_offline_fallback PASSED      [ 69%]
tests/test_hydramind.py::test_routing_service_fallback_when_offline PASSED [ 72%]
tests/test_hydramind.py::test_data_quality_validator PASSED              [ 75%]
tests/test_hydramind.py::test_gis_utm_flood_extent_sqkm PASSED           [ 78%]
tests/test_hydramind.py::test_phase_c_calibration_shap_and_confidence PASSED [ 81%]
tests/test_hydramind.py::test_phase_c_history_districts_and_alert_workflow PASSED [ 84%]
tests/test_hydramind.py::test_phase_c_security_headers_and_size_limit PASSED [ 87%]
tests/test_hydramind.py::test_phase_1_ensemble_weights_loaded_and_predict_custom PASSED [ 90%]
tests/test_hydramind.py::test_phase_1_missing_weights_file_fallback PASSED [ 93%]
tests/test_lstm_parity.py::test_lstm_numpy_matches_committed_keras_fixture PASSED [ 96%]
tests/test_lstm_parity.py::test_lstm_numpy_matches_live_keras_if_tf_installed PASSED [100%]

================= 33 passed, 19 warnings in 91.13s (0:01:31) ==================
```

---

## 3. Frontend Tests & Production Build (`node --test` + `vite build`)

```text
ℹ tests 10
ℹ suites 0
ℹ pass 10
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 498.365

vite v5.4.21 building for production...
✓ 91 modules transformed.
dist/index.html                                  0.81 kB │ gzip:   0.50 kB
dist/assets/index-CiyVqRRE.css                  67.24 kB │ gzip:  12.59 kB
dist/assets/RiskSummaryModal-BVoGmeKz.js         8.66 kB │ gzip:   2.83 kB
dist/assets/SatelliteArchiveModal-IY7CCfBN.js    8.67 kB │ gzip:   3.11 kB
dist/assets/AIPredictorModal-pBfGVR_G.js        14.98 kB │ gzip:   4.78 kB
dist/assets/index-yDZvjxXX.js                  367.92 kB │ gzip: 114.82 kB
✓ built in 8.36s
```

---

## 4. Live URL Check (`2026-12-13 22:22:40 IST`)

| Target | Result |
|---|---|
| `https://hydramind-enkn.vercel.app/` | `not reachable from this environment; verify manually` (timed out at 20s) |
| `https://hydramind.onrender.com/health` | `not reachable from this environment; verify manually` (timed out at 75s) |
| `https://hydramind.onrender.com/api/v1/model-status` | `not reachable from this environment; verify manually` (timed out at 20s) |

*(Prior observed live verification from `2026-12-08 22:52 IST` is recorded in `docs/LIVE_CHECK.md`.)*

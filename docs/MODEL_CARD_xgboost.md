# Model Card: XGBoost Spatial Susceptibility Classifier

- **Generated:** `2026-12-19T19:55:03.646988+00:00`
- **Artifact:** `backend/models/flood_susceptibility.json` + Platt calibrator `backend/models/xgb_calibrator.json`
- **Production Weight:** `w_xgb = 1.00` (XGBoost-only kept because real test split has `0` positives `< 5`).
- **Stacking Experiment (`STACKING_ENABLED=false`):** `F1 = 0.308 [0.000, 0.600]`, `ROC-AUC = 0.962` vs Blend `F1 = 0.842` vs XGB-only `F1 = 0.842`.

## Training Data & Labels
- **12 Input Features:** `dist_to_river_m`, `dist_to_drain_m`, `drainage_density`, `building_density`, `road_density`, `elevation_m`, `slope_deg`, `rainfall_current_rainfall_mm`, `rainfall_soil_moisture_pct`, `soil_clay_pct`, `soil_sand_pct`, `soil_permeability`.
- **Label Provenance:** Synthetic rule-derived proxies (`SYNTHETIC FALLBACK`, `n=2,018` spatial rows). Real-event coverage in `events_real.csv` is `2` verified (`yes`) positives.

## Evaluation Metrics (1000x Bootstrap 95% CI)
- **Spatial `GroupKFold` (4 Nilgiris zones, synthetic):** `F1 = 0.590 [0.546, 0.632]`, `ROC-AUC = 0.846 [0.826, 0.867]`, `PR-AUC = 0.669`.
- **Platt Calibration OOF Brier:** `0.1119` → `0.1065`.
- **Split-Conformal Uncertainty (`backend/models/conformal.json`, `UNCERTAINTY_ENABLED=false`):** `q_hat = 0.29634` (`alpha = 0.10`, `n_calibration = 1,009`, synthetic held-out coverage `0.8969` on `n = 1,009`; `alpha = 0.20` -> `q_hat = 0.231456`, coverage `0.7978`). Returns `null` / `"not calibrated"` if `n_calibration < 50`.
- **Temporal Held-Out Test (`n=76`, synthetic):** `F1 = 0.842 [0.615, 1.000]`, `ROC-AUC = 0.945`.
- **CPU Latency:** `4.66 ms` (1 cell), `6.18 ms` (500 cells).

## Intended Use & Limits
- **Intended Use:** Academic research prototype for hyper-local flood/landslide susceptibility mapping in The Nilgiris, Wayanad, and Chennai.
- **Out-of-Scope / Limits:** Not operationally validated against IMD/NDMA warnings; real-event test split currently has `insufficient positives` (`< 5`).

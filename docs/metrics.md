# HydraMind Model Evaluation & Benchmarks

> **Data Provenance Notice**: All training/evaluation metrics below are generated reproducibly by `ml_models/evaluate_and_train.py`. As documented in `ml_models/nilgiris_landslide_dataset.xlsx`, the underlying rainfall, soil, and event records are **synthetic/illustrative** placeholders rather than observed GSI/NDMA field labels. These metrics measure how well the models learn the spatial-hydrological proxy structure and temporal sequence patterns, and should not be cited as operational field accuracy.

## 1. XGBoost Spatial Cross-Validation (`GroupKFold`, 4 Nilgiris Zones)

- **Dataset**: 2018 samples across 4 spatial elevation zones (`Kallar` 300–850 m, `Coonoor` 1100–2100 m, `Kotagiri` 1200–2250 m, `Ooty` 1950–2637 m) + 18 inventory event points.
- **Split strategy**: `GroupKFold(n_splits=4)` holding out one entire geographic zone per fold (no random row leakage).

| Metric | Out-of-Fold Score |
|---|---|
| Precision | 0.685 |
| Recall | 0.517 |
| F1 Score | 0.590 |
| ROC-AUC | 0.846 |
| PR-AUC (Average Precision) | 0.669 |
| Brier Score (lower is better) | 0.1119 |

### Per-Zone Spatial Holdout Breakdown

| Fold | Held-Out Zone | Test Samples | Positives | Precision | Recall | F1 | ROC-AUC | PR-AUC |
|---|---|---|---|---|---|---|---|---|
| 1 | Kotagiri | 506 | 83 | 0.608 | 0.578 | 0.593 | 0.856 | 0.656 |
| 2 | Coonoor | 506 | 100 | 0.637 | 0.580 | 0.607 | 0.856 | 0.703 |
| 3 | Ooty | 505 | 49 | 0.659 | 0.592 | 0.624 | 0.917 | 0.672 |
| 4 | Kallar | 501 | 172 | 0.813 | 0.430 | 0.563 | 0.804 | 0.727 |

### Confusion Matrix (Out-of-Fold, threshold = 0.50)

| | Predicted 0 (Safe) | Predicted 1 (Risk) |
|---|---|---|
| **Actual 0 (Safe)** | 1518 | 96 |
| **Actual 1 (Risk)** | 195 | 209 |

### Calibration Curve (5 Uniform Probability Bins)

| Mean Predicted Prob | Observed Positive Fraction |
|---|---|
| 0.042 | 0.089 |
| 0.283 | 0.296 |
| 0.500 | 0.383 |
| 0.696 | 0.481 |
| 0.940 | 0.832 |

### TreeSHAP Feature Importance (Mean |SHAP|)

| Rank | Feature | Mean |SHAP| |
|---|---|---|
| 1 | `rainfall_current_rainfall_mm` | 1.5345 |
| 2 | `elevation_m` | 0.9530 |
| 3 | `dist_to_river_m` | 0.7563 |
| 4 | `rainfall_soil_moisture_pct` | 0.4012 |
| 5 | `slope_deg` | 0.3901 |
| 6 | `soil_clay_pct` | 0.2561 |
| 7 | `building_density` | 0.2349 |
| 8 | `dist_to_drain_m` | 0.2179 |
| 9 | `road_density` | 0.1839 |
| 10 | `soil_sand_pct` | 0.1767 |
| 11 | `soil_permeability` | 0.1668 |
| 12 | `drainage_density` | 0.1567 |

## 2. Temporal LSTM & Ensemble Ablation Study

Evaluated on the held-out last 20% timeline per monitoring station (`n = 76` sequences, `11` positive flood-risk days).
**Important limitation**: Because only 11 positive days exist in this synthetic test split, LSTM-only F1 is modest (`0.286` in `metrics_summary.txt`). We therefore position the LSTM strictly as a **temporal rainfall-trend component** rather than a standalone predictor.

| Model Variant | Precision | Recall | F1 | ROC-AUC | PR-AUC |
|---|---|---|---|---|---|
| IMD Rain Threshold (`>= 64.5 mm/24h`) | 1.000 | 0.273 | 0.429 | 0.636 | 0.378 |
| LSTM Only (7-day sequence) | 0.300 | 0.273 | 0.286 | 0.663 | 0.271 |
| XGBoost Only (spatial + current rain) | 0.391 | 0.818 | 0.529 | 0.884 | 0.655 |
| Ensemble (`0.35 * LSTM + 0.65 * XGBoost`) | 0.444 | 0.727 | 0.552 | 0.913 | 0.772 |

### Ensemble Weight Sensitivity Sweep (`w_lstm + w_xgb = 1.0`)

| `w_lstm` | `w_xgb` | Precision | Recall | F1 | ROC-AUC | PR-AUC |
|---|---|---|---|---|---|---|
| 0.00 | 1.00 | 0.391 | 0.818 | 0.529 | 0.884 | 0.655 |
| 0.15 | 0.85 | 0.400 | 0.727 | 0.516 | 0.905 | 0.727 |
| 0.25 | 0.75 | 0.421 | 0.727 | 0.533 | 0.909 | 0.743 |
| 0.35 | 0.65 | 0.444 | 0.727 | 0.552 | 0.913 | 0.772 |
| 0.50 | 0.50 | 0.556 | 0.455 | 0.500 | 0.892 | 0.667 |
| 0.65 | 0.35 | 0.556 | 0.455 | 0.500 | 0.842 | 0.457 |
| 1.00 | 0.00 | 0.300 | 0.273 | 0.286 | 0.663 | 0.271 |

## 3. Measured CPU Inference Latency

| Operation | Measured Mean Latency |
|---|---|
| LSTM 7-day sequence (`NumPy/h5py`) | 1.23 ms |
| XGBoost single cell (12 features) | 3.21 ms |
| XGBoost 500-cell district batch | 4.27 ms |

*Note: End-to-end `/api/v1/predict` latency on first uncached request is dominated by external OpenStreetMap / DEM / Open-Meteo HTTP calls (seconds), not model inference.*

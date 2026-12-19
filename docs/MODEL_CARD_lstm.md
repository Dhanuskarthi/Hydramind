# Model Card: LSTM 7-Day Temporal Rainfall Forecaster

- **Generated:** `2026-12-19T17:12:40.114017+00:00`
- **Artifact:** `backend/models/flood_risk_lstm.keras` (loaded via `h5py` + NumPy in production; `max parity diff = 4.17e-07` vs Keras).
- **Production Role:** `w_lstm = 0.00` (surfaced as informational `temporal_trend` only). Synthetic validation tie-break sweep (`(F1, ROC-AUC, -log_loss)`) selected `w_lstm = 0.15` on synthetic val, but production stays `0.00` because real test split has `0` positives `< 5`.

## Inputs & Training Data
- **Inputs:** 7-day sequence of `[Rainfall_mm_24hr, Cumulative_3day_mm, Cumulative_7day_mm, Soil_Moisture_avg]`.
- **Splits:** Chronological station split (`Train n=192`, `Val n=72`, `Test n=76` on synthetic workbook); Open-Meteo `2018–2025` real evaluation has `2` verified positives.

## Evaluation Metrics (1000x Bootstrap 95% CI)
- **Temporal Held-Out Test (`n=76`, `11` pos, synthetic):** `F1 = 0.286 [0.000, 0.516]`, `ROC-AUC = 0.663 [0.469, 0.831]`, `PR-AUC = 0.271`.
- **CPU Latency:** `1.20 ms` per 7-day sequence.

## Intended Use & Limits
- **Intended Use:** Informational 7-day rainfall trend indicator (`Rainfall trend (informational, not in score)`).
- **Limits:** Small held-out sample size (`n=76`) yields wide CIs; coarse reanalysis grid cells under-report localised cloudburst peaks. Conformal intervals (`backend/models/conformal.json`, `UNCERTAINTY_ENABLED=false`) apply to the production `XGBoost` score, not the informational LSTM trend.

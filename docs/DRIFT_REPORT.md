# HydraMind Feature & Prediction Drift Report

- **Generated:** `2026-12-19T18:34:57.902637+00:00`
- **Sample Sizes:** `n_recent = 10`, `n_train = 2018` (minimum `30` recent rows required)
- **Status:** `insufficient_recent_data` — insufficient recent data (n=10, minimum 30 required) vs 2018 training rows.

| Feature / Signal | PSI | KS Statistic | KS p-value | Interpretation |
|---|---:|---:|---:|---|
| `rainfall_current_rainfall_mm` | N/A | N/A | N/A | insufficient recent data (n=10) |

> Note: PSI thresholds (`0.10` / `0.25`) are rules of thumb, not calibrated operational alarms.

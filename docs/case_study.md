# Case Study: Turning a Fragile Hackathon Prototype into an Honest Disaster-Risk System

## 1. Problem
HydraMind started as a fast-built flood & landslide dashboard combining FastAPI, React/Leaflet, XGBoost, and Keras LSTM. On closer inspection, several critical issues made it unsafe and indefensible: model paths pointed outside the repository (`parents[4]`), XGBoost expected 12 features while inference sent 8, synthetic alerts used `new Date()` to look like live emergencies, and `README.md` claimed unverified `<25 ms` speeds.

## 2. Data
The repository included `nilgiris_landslide_dataset.xlsx`, whose own README noted its records were synthetic placeholders, alongside `xgb_training_data.csv` capped at `2–600 m` elevation (whereas The Nilgiris reaches `2,637 m`). I rebuilt the evaluation pipeline (`ml_models/evaluate_and_train.py`) to cover `300–2,637 m` across four Nilgiris elevation zones (`Kallar`, `Coonoor`, `Kotagiri`, `Ooty`), kept explicit provenance disclaimers, and evaluated with 4-fold spatial `GroupKFold`.

## 3. Model
- **XGBoost (12 shared features via `app/ai/features.py`)**: Spatial `GroupKFold` achieved `ROC-AUC = 0.846`, `PR-AUC = 0.669`, `F1 = 0.590`.
- **Keras LSTM (`flood_risk_lstm.keras`)**: Standalone test `F1` was `0.286` (`n = 76`, 11 positives), so I repositioned it as a temporal rainfall-trend signal rather than a standalone predictor.
- **Validation-Only Weight Selection**: On the chronological Train/Val/Test split (`n = 76` test, real station `Elevation_m` only), validation selected `w_lstm = 0.00, w_xgb = 1.00` (`F1 = 0.842`, `ROC-AUC = 0.945`), while plain Logistic Regression (`rain+soil`) achieved `F1 = 0.900` because the synthetic label is rule-derived.

## 4. What Failed (and How It Was Fixed)
- **TensorFlow Runtime on 512 MB Free Tier & Windows**: Importing full TensorFlow (~450 MB RAM) failed DLL initialization locally and risked OOM on Render. Solution: extract the exact trained LSTM/Dense matrices from `flood_risk_lstm.keras` via `h5py` and execute the forward pass in NumPy (`1.23 ms`).
- **Silent Geography & Model Fallbacks**: `OSMService` previously substituted Chennai's bounding box when any non-Nilgiris lookup failed, and `/predict/custom` hid errors in `try/except` blocks. Solution: fail loudly on unresolved districts, expose `/api/v1/model-status` in the UI footer, and return explicit `source` fields.

## 5. What I Learned
In safety-critical software, **engineering honesty matters more than inflated accuracy numbers**. Separating static GIS caching from live weather inference, enforcing spatial cross-validation, and labelling demo/indicative outputs clearly turned a fragile demo into a defensible, reproducible engineering project.

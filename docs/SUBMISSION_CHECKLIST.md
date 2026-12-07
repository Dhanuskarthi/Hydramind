# HydraMind Final Submission & Viva Checklist

## 1. URLs to Open Before the Viva

1. **Live Frontend (Vercel):** `https://hydramind-enkn.vercel.app`
2. **Backend Health (Render):** `https://hydramind.onrender.com/health` *(open 5 min early to wake Render free-tier)*
3. **Model Status:** `https://hydramind.onrender.com/api/v1/model-status`
4. **Supported Districts:** `https://hydramind.onrender.com/api/v1/districts`
5. **GitHub Repo & Actions:** `https://github.com/Dhanuskarthi/Hydramind/actions`

---

## 2. 3-Minute Demo Script

- **0:00 – 0:30 (Honesty & Baseline):** Show immediate `baselineData.js` render, the **`DEMO / SAMPLE DATA`** banner + research-prototype disclaimer, and the bottom **Model & Source Status** footer.
- **0:30 – 1:15 (Map, TreeSHAP & Sparkline):** Click a high-risk cell to show its Platt-calibrated probability, `confidence_tag`, and **Why (Top 3 TreeSHAP Drivers)** popup. Show the top-right `WindyInfoPanel` (with `Rainfall trend (informational)` + `/api/v1/history` sparkline).
- **1:15 – 2:00 (Risk Summary & Satellite Archive):** Open **Risk Summary**, then **Satellite Archive → Nilgiris 2009** (point out Cartosat-1 sensor & `illustrative` polygon note).
- **2:00 – 2:45 (AI Predictor & Second District):** Open **AI Predictor**, run *Coonoor Ghat Flash Flood* against `POST /api/v1/predict/custom`, point out `weights_source: "validation_selected"` (`w_lstm: 0.0, w_xgb: 1.0`), `calibration_applied_to: "xgboost_only"`, and `temporal_trend`. Switch to **Wayanad** (`1,656` precomputed cells) in the search bar.
- **2:45 – 3:00 (Verification & Close):** Show `docs/metrics.md` and `26+` passing backend tests + green CI.

---

## 3. Backup Screen Recording Steps (Render Cold-Start Contingency)

1. Record a 3-minute 1080p MP4 walkthrough after warming `/health`.
2. Capture: (a) `/health` (`frontend_bundle: true`), (b) `/api/v1/model-status`, (c) cell popup with TreeSHAP + `confidence_tag`, (d) `AI Predictor` backend response, (e) `Wayanad` map load.
3. Keep a local backup terminal ready (`cd backend && .\venv\Scripts\uvicorn.exe app.main:app --port 8000` and `cd frontend && npm run dev`).

---

## 4. 10 Numbers to Quote from Memory (with Exact Sources)

| # | Metric / Fact | Exact Value | Source |
|---|---|---|---|
| 1 | **XGBoost Spatial `GroupKFold` ROC-AUC** | `0.846 [0.826, 0.867]` (`n=2,018`, 4 zones) | `docs/metrics.md` |
| 2 | **XGBoost Spatial `GroupKFold` F1 & PR-AUC** | `F1 = 0.590 [0.546, 0.632]`, `PR-AUC = 0.669` | `docs/metrics.md` |
| 3 | **Spatial Logistic Regression (12f) vs RF (12f)** | `LogReg F1 = 0.611`, `RF F1 = 0.562` | `docs/metrics.md` |
| 4 | **Temporal Test Set (`n=76`, 11 pos): LogReg vs XGBoost** | `LogReg F1 = 0.900 [0.737, 1.000]`, `XGB F1 = 0.842 [0.615, 1.000]` | `docs/metrics.md` |
| 5 | **Temporal Test Set: LSTM Only** | `F1 = 0.286 [0.000, 0.516]`, `ROC-AUC = 0.663` | `docs/metrics.md` |
| 6 | **Validation-Selected Ensemble Weights** | `w_lstm = 0.00`, `w_xgb = 1.00` (selected on Val `Jul 26–Aug 12`) | `backend/models/ensemble_weights.json` |
| 7 | **Platt Calibration OOF Brier Improvement** | `0.1119 → 0.1065` | `backend/models/xgb_calibrator.json` |
| 8 | **LSTM NumPy/h5py vs Keras Max Parity Diff** | `4.17e-07` across 25 inputs (tolerance `1e-4`) | `backend/tests/test_lstm_parity.py` |
| 9 | **Wayanad Second-District Grid & Latency** | `1,656` cells; Cold `14.24 s`, Warm `0.146 ms`, Python peak `15.70 MB` | `backend/benchmark_predict.py` |
| 10 | **Render Free-Tier Memory & Feature Schema** | `512 MB` RAM limit, `12` shared `FEATURE_COLUMNS` | `backend/app/ai/features.py` |

---

## 5. Latest Live Verification Snapshot (`docs/LIVE_CHECK.md`)

```text
[2026-12-07 20:48:44 IST] Render /health -> HTTP 200 (830.3 ms) | {"status":"ok","frontend_bundle":false}
[2026-12-07 20:48:44 IST] Render /api/v1/model-status -> HTTP 200 (106.7 ms) | {"xgboost":"loaded","xgboost_calibrated":true,"lstm":"loaded","unet":"fallback"}
[2026-12-07 20:48:45 IST] Vercel / -> HTTP 200 (824.0 ms)
[2026-12-07 20:48:45 IST] Vercel proxy /api/v1/model-status -> HTTP 200 (345.4 ms)
```

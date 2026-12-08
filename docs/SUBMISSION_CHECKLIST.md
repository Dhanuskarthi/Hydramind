# HydraMind Final Submission & Viva Checklist

## 1. URLs to Open Before the Viva

1. **Live Frontend (Vercel):** `https://hydramind-enkn.vercel.app`
2. **Backend Health (Render):** `https://hydramind.onrender.com/health` *(open 5 min early to wake Render free-tier; ~49 s cold start observed)*
3. **Model Status:** `https://hydramind.onrender.com/api/v1/model-status`
4. **Supported Districts:** `https://hydramind.onrender.com/api/v1/districts`
5. **GitHub Repo & Actions:** `https://github.com/Dhanuskarthi/Hydramind/actions` *(CI jobs: `backend` [Python 3.11, 3.12], `frontend` [Node 20], `flutter` [3.29.0])*

---

## 2. 3-Minute Demo Script

- **0:00 – 0:30 (Honesty & Baseline):** Show immediate `baselineData.js` render, the **`Waking server` / `DEMO / SAMPLE DATA`** banner + research-prototype disclaimer, and the bottom **Model & Provenance** footer (`U-Net: disabled (no weights)`, `Weights: 0.00 LSTM / 1.00 XGBoost (synthetic-val)`).
- **0:30 – 1:15 (Map, TreeSHAP & Sparkline):** Click a high-risk cell to show its Platt-calibrated probability, `confidence_tag`, and plain-language **Why (Top 3 Contributing Factors)** popup. Show the top-right `WindyInfoPanel` (`Rainfall trend (informational)` + `/api/v1/history` sparkline).
- **1:15 – 2:00 (Summary, Alerts & Archive):** Open **Summary & Alerts** (point out indicative estimates and `AlertPanel` showing `draft`/`approved`/`rejected` + **`Dispatch is not enabled (prototype)`**), then **Archive → Nilgiris 2009** (`illustrative` polygon note).
- **2:00 – 2:45 (AI Simulator & Second District):** Open **AI Simulator**, run *Coonoor Ghat Flash Flood* against `POST /api/v1/predict/custom`, point out `weights_source: "validation_selected_synthetic"` (`w_lstm: 0.0, w_xgb: 1.0`), `calibration_applied_to: "xgboost_only"`, and `temporal_trend`. Switch to **Wayanad** (`1,656` precomputed cells) in the search bar.
- **2:45 – 3:00 (Verification & Close):** Show `docs/metrics.md` (separating `SYNTHETIC (rule-derived proxy)` vs `REAL (Open-Meteo + events_real.csv, n real positives = 2)` with `< 5` positives guard and separate In-sample vs Out-of-sample tables), `29` passing backend tests + `7` frontend tests + `docs/screenshots/README.md`.

---

## 3. Backup Screen Recording Steps (Render Cold-Start Contingency)

1. Record a 3-minute 1080p MP4 walkthrough after warming `/health`.
2. Capture: (a) `/health` (`storage_mode: "ephemeral"`), (b) `/api/v1/model-status`, (c) cell popup with TreeSHAP + `confidence_tag`, (d) `AI Simulator` backend response, (e) `Wayanad` map load.
3. Keep a local backup terminal ready (`cd backend && .\venv\Scripts\uvicorn.exe app.main:app --port 8000` and `cd frontend && npm run dev`).

---

## 4. 10 Numbers to Quote from Memory (with Exact Sources)

| # | Metric / Fact | Exact Value | Source |
|---|---|---|---|
| 1 | **XGBoost Spatial `GroupKFold` ROC-AUC** | `0.846 [0.826, 0.867]` (`n=2,018`, 4 zones, `SYNTHETIC`) | `docs/metrics.md` |
| 2 | **XGBoost Spatial `GroupKFold` F1 & PR-AUC** | `F1 = 0.590 [0.546, 0.632]`, `PR-AUC = 0.669` | `docs/metrics.md` |
| 3 | **Spatial Logistic Regression (12f) vs RF (12f)** | `LogReg F1 = 0.611`, `RF F1 = 0.562` | `docs/metrics.md` |
| 4 | **Temporal Test Set (`n=76`, 11 pos): LogReg vs XGBoost** | `LogReg F1 = 0.900 [0.737, 1.000]`, `XGB F1 = 0.842 [0.615, 1.000]` | `docs/metrics.md` |
| 5 | **Temporal Test Set: LSTM Only** | `F1 = 0.286 [0.000, 0.516]`, `ROC-AUC = 0.663` | `docs/metrics.md` |
| 6 | **Production Ensemble Weights (`validation_selected_synthetic`)** | `w_lstm = 0.00`, `w_xgb = 1.00` (selected on synthetic Val `Jul 26–Aug 12`) | `backend/models/ensemble_weights.json` |
| 7 | **Real Open-Meteo Archive & Verified Events** | `6,848` raw days → `6,624` sequences, `2` verified `yes` in-district positives (`insufficient positives` `< 5` guard; OOS `2023-11-23 Coonoor` at `93.4%` percentile, `17.80 mm` rain) | `docs/metrics.md` |
| 8 | **Platt Calibration OOF Brier Improvement** | `0.1119 → 0.1065` | `backend/models/xgb_calibrator.json` |
| 9 | **LSTM NumPy/h5py vs Keras Max Parity Diff** | `4.17e-07` across 25 inputs (tolerance `1e-4`) | `backend/tests/test_lstm_parity.py` |
| 10 | **Wayanad Grid & Render Limits** | `1,656` cells; Cold `14.24 s`, Warm `0.146 ms`; Render `512 MB` RAM, `storage_mode: "ephemeral"` | `backend/benchmark_predict.py` |

---

## 5. Latest Live Verification Snapshot (`docs/LIVE_CHECK.md`)

```text
[2026-12-08 19:16–19:20 IST] Render /health (cold) -> HTTP 200 (48.52 s) | {"status":"ok","frontend_bundle":false,"storage_mode":"ephemeral"}
[2026-12-08 19:17 IST] Render /health (warm) -> HTTP 200 (639 ms)
[2026-12-08 19:17 IST] Render /api/v1/model-status -> HTTP 200 | {"xgboost":"loaded","xgboost_calibrated":true,"lstm":"loaded","unet":"fallback"}
[2026-12-08 19:18 IST] Render POST /api/v1/predict?district_name=Nilgiris (warm) -> HTTP 200 (5.14 s) | ACAO: https://hydramind-enkn.vercel.app
[2026-12-08 19:19 IST] Vercel / -> HTTP 200 | Proxy /api/v1/model-status -> HTTP 200
```

# HydraMind Final Submission & Viva Checklist

## 1. URLs to Open Before the Viva

1. **Live Frontend (Vercel):** `https://hydramind-enkn.vercel.app`
2. **Backend Health (Render, API-only native Python):** `https://hydramind.onrender.com/health` *(UI served by Vercel; open 5 min early to wake Render free-tier — ~49 s cold start observed)*
3. **Model Status:** `https://hydramind.onrender.com/api/v1/model-status`
4. **Supported Districts:** `https://hydramind.onrender.com/api/v1/districts`
5. **GitHub Repo & Actions:** `https://github.com/Dhanuskarthi/Hydramind/actions` *(CI jobs: `backend` [Python 3.11, 3.12], `frontend` [Node 20], `flutter` [3.29.0])*

---

## 2. 3-Minute Demo Script

- **0:00 – 0:30 (Honesty & Baseline):** Show immediate Light-mode render from `baselineData.js`, click the top-bar **`SAMPLE DATA` / `Waking server` / `LIVE`** pill to open **Details & Data Provenance** (`0.00 LSTM / 1.00 XGBoost (validation-selected, synthetic labels)`, `U-Net: disabled (no weights)`), and toggle Dark theme.
- **0:30 – 1:15 (Layers, Legend & Details Drawer):** Expand **⚙ Layers & Legend** and click the gradient bar (5 colour-blind-safe steps with icons/labels). Click a cell to open **DetailsDrawer** showing Platt-calibrated probability, `confidence_tag`, top 3 plain-language SHAP factors, indicative depth/surge, and `Rainfall trend (informational, not in score)`.
- **1:15 – 2:00 (Summary, Alerts & Archive):** Open **Summary** (indicative estimates + `AlertPanel` with `Dispatch is not enabled (prototype)`), then **Archive → Nilgiris 2009** (`illustrative` polygon note).
- **2:00 – 2:45 (Simulator & Second District):** Open **Simulator**, run *Coonoor Ghat Flash Flood* against `POST /api/v1/predict/custom`, point out `weights_source: "validation_selected_synthetic"` and `calibration_applied_to: "xgboost_only"`. Switch to **Wayanad** (`1,656` precomputed cells) in search.
- **2:45 – 3:00 (Limits, Metrics & Verification):** Open **How this was trained & limits** in the footer, cite `docs/metrics.md` (`2` verified `yes` real events, `< 5` positives guard, `1` held-out event at `93.4%`), `63 passed + 2 skipped` backend tests (without TensorFlow/Postgres; `64 passed` locally with TensorFlow) + `11` frontend passing tests, and `0` `axe-core` violations (`docs/screenshots/README_round6.md`).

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
[2026-12-08 19:16 IST] Render /health (cold) -> HTTP 200 (48.52 s) | {"status":"ok","frontend_bundle":false,"storage_mode":"ephemeral"}
[2026-12-08 22:52 IST] Render /health (warm) -> HTTP 200 (122 ms) | API-only native Python; UI served by Vercel
[2026-12-08 22:52 IST] Render POST /api/v1/predict?district_name=Nilgiris (warm) -> HTTP 200 (4.67 s) | ACAO: https://hydramind-enkn.vercel.app
[2026-12-08 22:53 IST] Vercel / -> HTTP 200 | Proxy /health -> HTTP 200 | Playwright console_errors=0, http_errors=0
```


---

## 6. Verify Manually Before the Viva

1. **GitHub Actions Tab (`https://github.com/Dhanuskarthi/Hydramind/actions`):** Confirm `backend` (Python `3.11` and `3.12`), `frontend` (Node `20`), and `flutter` (`3.29.0`) jobs are all green on the latest `main` commit.
2. **Cold-Start Phone & Laptop Check:** Open `https://hydramind-enkn.vercel.app` on both a phone and a laptop after Render has been idle (`>= 15 min`) — verify the `SAMPLE DATA` / `Waking server` pill appears immediately over the sample map (no blank screen), then transitions to `LIVE • HH:MM IST`.
3. **Render Health & Model Endpoints:** Confirm `https://hydramind.onrender.com/health` returns `storage_mode: "ephemeral"` and `https://hydramind.onrender.com/api/v1/model-status` shows `xgboost: "loaded"` and `lstm: "loaded"`.
4. **Offline Backup Recording:** Keep a local 3-minute 1080p MP4 screen recording (and local `uvicorn` + `npm run dev` terminal) ready in case Wi-Fi drops during the viva.

---

## 7. What `v1.2` vs `v1.3` Contain

| Release | Scope |
|---|---|
| **`v1.2-submission`** | Clean single-header Light/Dark UI (`0` `axe-core` violations), Nilgiris/Wayanad/Chennai grids, TreeSHAP + Platt calibration, honest synthetic vs `2`-event real evaluation (`< 5` guard), `33` backend + `10` frontend tests. |
| **`v1.3` (`v1.3-labels`)** | Adds real-label workbench (`events_real.csv`: `6` `verified=yes`, `50` `partial`; `verification_queue.csv`, `verify_labels_assist.py`, `apply_reviewed_labels.py`), calibrated `conformal.json`, cost-threshold tuner (`tuned: false`), `UNET_ENABLED=false` offline pipeline, `REQUIRE_TWO_PERSON_APPROVAL=false`, `X-API-Key` feedback export + PII guard, `EN / தமிழ்` toggle (`docs/I18N_NOTES.md`), and `64` backend + `11` frontend tests. |

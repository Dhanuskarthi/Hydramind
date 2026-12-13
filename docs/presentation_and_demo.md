# HydraMind — Presentation Outline & 3-Minute Demo Script

## Part 1: 9-Slide Presentation Outline (with Speaker Notes)

### Slide 1: Title & Disclaimer
- **Content**: HydraMind — District-Scale Flood & Landslide Risk Mapping Prototype (FastAPI + React/Leaflet + XGBoost + LSTM).
- **Speaker Notes**: Introduce the project as a research prototype for hyper-local flood/landslide risk visualization, noting upfront that it is not an official warning system and follows IMD/NDMA advisories.

### Slide 2: Problem Statement
- **Content**: Why coarse $10\text{–}50\text{ km}$ regional forecasts miss steep Western Ghats valleys (Coonoor, Kallar, Kotagiri, Ooty: $300\text{–}2,637\text{ m}$).
- **Speaker Notes**: Explain how terrain slope, river proximity, and antecedent soil moisture cause localized flash floods and landslides that macro weather bulletins cannot resolve.

### Slide 3: System Architecture
- **Content**: Mermaid architecture diagram (Open Data Ingestion $\rightarrow$ Disk Grid Cache $\rightarrow$ Dual-Stream Ensemble $\rightarrow$ DecisionEngine $\rightarrow$ Web Dashboard).
- **Speaker Notes**: Highlight the separation between static GIS layers (cached to disk via `grid_cache.py`) and live weather + ML inference.

### Slide 4: Data Sources & Honest Provenance
- **Content**: Open-Meteo, SRTM DEM, OpenStreetMap, SoilGrids, plus explicit note on `nilgiris_landslide_dataset.xlsx` (synthetic/illustrative schema).
- **Speaker Notes**: Be transparent: no real GSI/NDMA field labels were bundled, so we clearly label synthetic training data and UI demo baselines.

### Slide 5: Dual-Stream ML Architecture & Evidence-Based Weights
- **Content**: Shared 12-feature `FEATURE_COLUMNS` (`features.py`), Platt-calibrated XGBoost (`w_xgb = 1.00`), Keras LSTM (`w_lstm = 0.00`, loaded via lightweight `h5py`+NumPy and surfaced as informational `temporal_trend`), optional U-Net (`fallback`). Weights loaded from `models/ensemble_weights.json`.
- **Speaker Notes**: Explain why we load `.keras` weights with `h5py`+NumPy instead of full TensorFlow (~450 MB RAM) to fit Render's 512 MB free tier, and why validation-only weight selection set `w_lstm = 0.00` instead of overriding validation with a hardcoded prior.

### Slide 6: Spatial Evaluation, Leakage-Free Ablation & Real-Data Case Study
- **Content**: `GroupKFold` (`SYNTHETIC (rule-derived proxy)`, 1000x bootstrap CI): XGBoost `F1 = 0.590 [0.546, 0.632]`, `ROC-AUC = 0.846 [0.826, 0.867]`; LogReg (12f) `F1 = 0.611`, RF `F1 = 0.562`. Temporal Train/Val/Test (`n=76` test, real station `Elevation_m` only): LogReg `F1 = 0.900`, RF `0.842`, XGB `0.842`, LSTM `0.286`, Val-selected (`0.00/1.00`) `0.842`. Real-data (`6,848` raw days → `6,624` seqs, `2` verified `yes` positives; `partial` & `out_of_district` excluded): `insufficient positives` (`< 5`) for headline Test F1/ROC-AUC; In-sample `2019-08-09 Ooty` `0.9933` (`100.0%`, memorisation only); OOS `2023-11-23 Coonoor` `17.80 mm` rain, `93.4%` percentile (1 held-out event, inconclusive).
- **Speaker Notes**: Emphasize leakage-free evaluation (spatial `GroupKFold` + chronological Train/Val/Test with validation-only weight selection, real station elevation without invented terrain constants, and honest comparison against non-rule baselines).

### Slide 7: Data Honesty, Explainability & Engineering Guardrails
- **Content**: `DEMO / SAMPLE DATA` banner, Platt-calibrated probabilities + `HIGH/MEDIUM/LOW` confidence, per-cell TreeSHAP "Why" panel, `/api/v1/history` sparkline, per-source status pills (`Open-Meteo`, `OSM`, `DEM`), SQLite alert approve/reject + audit log, 23 backend + 3 frontend tests, Python 3.11/3.12 CI.
- **Speaker Notes**: Show how disaster software requires extra safety engineering against silent fallbacks, uncalibrated scores, and fake alerts.

### Slide 8: Multi-District Generalization, Security & Performance
- **Content**: Precomputed `Wayanad` (1,656 cells) alongside `The Nilgiris` & `Chennai`; unsupported districts blocked (`400`); restricted CORS + 2 MB size cap + security headers; Cold `/predict` `14.2 s` vs Warm `0.15 ms`, peak Python alloc `15.7 MB` (fits 512 MB Render).
- **Speaker Notes**: Highlight portability beyond one district and measured free-tier memory discipline.

### Slide 9: Live Demo Walkthrough
- **Content**: Map hotspots, pulsing danger cells + TreeSHAP popup, Risk Summary modal, Custom AI Predictor (`source: xgboost`).
- **Speaker Notes**: Transition to the 3-minute live demo.

### Slide 10: Limitations & Future Scope
- **Content**: Synthetic fallback label provenance (`ml_models/DATA_SOURCES.md`), joining real GSI/Copernicus labels, PostGIS persistence, enabling `ENABLE_ALERT_DISPATCH`.
- **Speaker Notes**: Conclude with concrete next steps.

---

## Part 2: 3-Minute Live Demo Script

- **0:00 – 0:30 | First Impression & Honesty Pill**:
  Show the clean Light-theme map rendered immediately from `baselineData.js` (`docs/screenshots/round6_after_1440_light.png`). Click the top-right **`SAMPLE DATA` / `Waking server` / `LIVE`** status pill to open the **Details & Data Provenance** popover (`0.00 LSTM / 1.00 XGBoost (validation-selected, synthetic labels)`, `U-Net: disabled (no weights)`). Toggle Dark theme (`🌙`).
- **0:30 – 1:15 | Layers, Legend & Cell Details Drawer**:
  Expand **⚙ Layers & Legend**, click the gradient bar to show the 5 colour-blind-safe steps with icons/labels. Click any grid cell to open the right-side **DetailsDrawer** (bottom sheet on phone) showing Platt-calibrated probability, confidence tag, top 3 plain-language SHAP factors, indicative depth/time-to-surge, and `Rainfall trend (informational, not in score)`.
- **1:15 – 2:00 | Summary, Alerts & Archive**:
  Open **Summary** (point out indicative estimates and `AlertPanel` with `draft`/`approved`/`rejected` + `Dispatch is not enabled (prototype)`), then **Archive → Nilgiris 2009** (`illustrative` polygon note).
- **2:00 – 2:45 | AI Simulator & Second District**:
  Open **Simulator**, run *Coonoor Ghat Flash Flood* against `POST /api/v1/predict/custom`, point out `weights_source: "validation_selected_synthetic"` (`w_lstm: 0.0, w_xgb: 1.0`) and `calibration_applied_to: "xgboost_only"`. Switch to **Wayanad** (`1,656` precomputed cells) in the search bar.
- **2:45 – 3:00 | Limits, Metrics & Verification**:
  Click **How this was trained & limits** in the footer (`AboutModal`), and cite `docs/metrics.md` (`2` verified `yes` real events, `< 5` positives guard, `1` held-out event at `93.4%`), `28 passed + 1 skipped` (without TensorFlow; `29 passed` locally with TensorFlow) + `10` frontend passing tests, and `0` `axe-core` violations (`docs/screenshots/README_round6.md`).

---

## Part 3: Backup Screen Recording Checklist (Render Cold-Start Contingency)

Before presenting live, record a 3-minute MP4 fallback in case Render's free-tier container is sleeping or Wi-Fi drops:
1. Pre-warm `https://hydramind.onrender.com/health` 5 minutes before the viva.
2. Verify `GET /api/v1/model-status` shows `xgboost: loaded`, `xgboost_calibrated: true`, `lstm: loaded`.
3. Record: (a) Nilgiris initial baseline + `SAMPLE DATA` status popover, (b) `DetailsDrawer` showing Platt-calibrated probability, `confidence_tag`, top 3 plain-language drivers, and informational rainfall sparkline, (c) `Simulator` backend run, (d) `Wayanad` `/predict` response.
4. Keep local `uvicorn app.main:app --port 8000` + `npm run dev` ready as an offline backup.

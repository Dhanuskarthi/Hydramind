# HydraMind — Presentation Outline & 3-Minute Demo Script

## Part 1: 9-Slide Presentation Outline (with Speaker Notes)

### Slide 1: Title & Disclaimer
- **Content**: HydraMind — District-Scale Flood & Landslide Risk Mapping Prototype (FastAPI + React/Leaflet + XGBoost + LSTM).
- **Speaker Notes**: Introduce the project as a research prototype for hyper-local flood/landslide risk visualization, noting upfront that it is not an official warning system and follows IMD/NDMA advisories.

### Slide 2: Problem Statement
- **Content**: Why coarse $10\text{–}50\text{ km}$ regional forecasts miss steep Western Ghats valleys (Coonoor, Kallar, Kotagiri, Ooty: $300\text{–}2,637\text{ m}$).
- **Speaker Notes**: Explain how terrain slope, river proximity, and antecedent soil moisture cause localized flash floods and landslides that macro weather bulletins cannot resolve.

### Slide 3: System Architecture
- **Content**: Mermaid architecture diagram (Open Data Ingestion $\rightarrow$ Disk Grid Cache $\rightarrow$ Dual-Stream Ensemble $\rightarrow$ DecisionEngine $\rightarrow$ React EOC).
- **Speaker Notes**: Highlight the separation between static GIS layers (cached to disk via `grid_cache.py`) and live weather + ML inference.

### Slide 4: Data Sources & Honest Provenance
- **Content**: Open-Meteo, SRTM DEM, OpenStreetMap, SoilGrids, plus explicit note on `nilgiris_landslide_dataset.xlsx` (synthetic/illustrative schema).
- **Speaker Notes**: Be transparent: no real GSI/NDMA field labels were bundled, so we clearly label synthetic training data and UI demo baselines.

### Slide 5: Dual-Stream ML Ensemble
- **Content**: Shared 12-feature `FEATURE_COLUMNS` (`features.py`), XGBoost (`0.65`), Keras LSTM (`0.35`, loaded via lightweight `h5py`+NumPy), optional U-Net (`fallback`).
- **Speaker Notes**: Explain why we load `.keras` weights with `h5py`+NumPy instead of full TensorFlow (~450 MB RAM) to fit Render's 512 MB free tier.

### Slide 6: Spatial Evaluation, Leakage-Free Ablation & TreeSHAP
- **Content**: Label Provenance: `SYNTHETIC FALLBACK`. `GroupKFold` (4 Nilgiris zones, 1000x bootstrap CI): XGBoost `F1 = 0.590 [0.546, 0.632]`, `ROC-AUC = 0.846 [0.826, 0.867]`; LogReg (12f) `F1 = 0.611`, RF `F1 = 0.562`. Temporal Train/Val/Test (`n=76` test, real station `Elevation_m` only): LogReg `F1 = 0.900`, RF `0.842`, XGB `0.842`, LSTM `0.286`, Val-selected ensemble (`0.00/1.00`) `0.842`. Top SHAP: Rainfall, Elevation, River Distance.
- **Speaker Notes**: Emphasize leakage-free evaluation (spatial `GroupKFold` + chronological Train/Val/Test with validation-only weight selection, real station elevation without invented terrain constants, and honest comparison against non-rule baselines).

### Slide 7: Data Honesty, Safety & Engineering Guardrails
- **Content**: `DEMO / SAMPLE DATA` banner, IST data age, `/api/v1/model-status` footer, no fake OSM geography, `X-API-Key` + rate-limited `/alerts/send`, 9 pytest checks + GitHub Actions CI.
- **Speaker Notes**: Show how disaster software requires extra safety engineering against silent fallbacks and fake alerts.

### Slide 8: Live Demo Walkthrough
- **Content**: Map hotspots, pulsing danger cells, Risk Summary modal, Custom AI Predictor (`source: xgboost`).
- **Speaker Notes**: Transition to the 3-minute live demo.

### Slide 9: Limitations & Future Scope
- **Content**: Real GSI/Sentinel-1 labels, PostGIS persistence, SMS/WhatsApp dispatch, Flutter `citizen_app` wiring.
- **Speaker Notes**: Conclude with concrete next steps.

---

## Part 2: 3-Minute Live Demo Script

- **0:00 – 0:30 | First Impression & Honesty Banners**:
  Point out the immediate render via `baselineData.js`, the amber **`DEMO / SAMPLE DATA – not real alerts`** banner + research disclaimer at the top, and the **Model Status Footer** (`XGBOOST: loaded | LSTM: loaded | UNET: fallback`) at the bottom.
- **0:30 – 1:15 | Interactive Map & Hotspots**:
  Click **Coonoor Ghat** and **Kallar Basin** in the top hotspot bar. Show the blinking `CRITICAL` / `HIGH` polygons, click a cell to inspect the HUD popup (elevation, river distance, slope), and expand **Precision Map Keys**.
- **1:15 – 2:00 | Risk Summary & Historical Archive**:
  Open **Risk Summary** to show the distribution bar and priority table. Then open **Satellite Archive**, select **The Nilgiris Cloudburst (2009)**, and point out the corrected Cartosat-1 sensor and `illustrative` polygon note.
- **2:00 – 2:45 | Custom AI Predictor**:
  Open **AI Predictor**, select the *Coonoor Ghat Flash Flood* preset, note the *Client Indicative Preview*, then click **Run Backend Model (XGBoost + LSTM)**. Show the returned `source: xgboost, lstm` and `(indicative estimate)` labels on depth/surge.
- **2:45 – 3:00 | Engineering & Close**:
  Briefly mention `docs/metrics.md` (spatial `GroupKFold` + ablation) and the 9/9 passing tests in `backend/tests/test_hydramind.py`.

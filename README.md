<div align="center">

# 🌊 HydraMind
### District-Scale Flood & Landslide Risk Mapping Prototype
**Adaptive Vector Grid • Dual-Stream Ensemble (Keras LSTM + XGBoost) • FastAPI + React/Leaflet**

[![Render Deployment](https://img.shields.io/badge/Render-Deployed%20Live-46E3B7?style=for-the-badge&logo=render&logoColor=white)](https://hydramind.onrender.com)
[![Vercel Live App](https://img.shields.io/badge/Vercel-Deployed%20Live-black?style=for-the-badge&logo=vercel&logoColor=white)](https://hydramind-enkn.vercel.app)
[![Python Version](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111.0-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18.3-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)](https://opensource.org/licenses/MIT)
[![UN SDGs](https://img.shields.io/badge/UN%20SDGs-11%20%7C%2013-0072BC?style=for-the-badge)](https://sdgs.un.org/)

<p align="center">
  <a href="#-the-critical-problem">The Problem</a> •
  <a href="#-key-features">Key Features</a> •
  <a href="#-system-architecture">Architecture</a> •
  <a href="#-ai-multi-model-ensemble">AI Pipeline</a> •
  <a href="#-interactive-ai-predictor">AI Predictor</a> •
  <a href="#-api-reference">API Reference</a> •
  <a href="#-quick-start">Quick Start</a>
</p>

---

</div>

## 📌 Executive Summary

Disasters don't wait for hourly weather reports. In steep terrain like the **Nilgiris Western Ghats** and densely populated river basins, monsoon cloudbursts trigger flash floods and slope debris flows within **30 to 45 minutes**.

Traditional flood models fail frontline emergency workers because:
1. **They operate at regional macro-scales** ($10\text{ km} - 50\text{ km}$ grids) that cannot resolve individual villages, culverts, or drainage basins.
2. **They suffer from 6-to-12 hour processing latency**, arriving long after bridges are swept away.
3. **They offer static probability maps** with no actionable civil defense routing or interactive scenario simulation.

**Headline Claim:** *A working open-data pipeline and UI; models trained on synthetic labels do not yet transfer to real events; measured gap and plan to close it.*

**HydraMind** is a research prototype for district-level flood and landslide risk mapping (`Vercel` serves the React/Vite UI; `Render` serves the native Python FastAPI API). By combining open-access terrain/hydrology layers (SRTM DEM, OpenStreetMap) and live weather telemetry (Open-Meteo) with calibrated **XGBoost** (`1.00` weight), **Keras LSTM** (`0.00` weight, informational rainfall trend), and optional **PyTorch U-Net** (disabled when weights are absent), HydraMind provides:
* **Clean, Accessible UI (`docs/screenshots/README_round6.md`)**: Light theme default + Dark theme toggle, `EN / தமிழ்` static UI toggle (`docs/I18N_NOTES.md`), 5-step colour-blind-safe palette with icons/labels, collapsible left layers/legend panel, right cell-details drawer (mobile bottom sheet), in-app `FeedbackModal`, `0` `axe-core` accessibility violations, and lazy-loaded modals (`370.29 kB` main JS).
* **Multi-District Grid Cache**: Precomputed `150m` adaptive vector grids for **The Nilgiris** and **Wayanad** (plus **Chennai** support; unsupported districts rejected with `400`).
* **Calibrated & Explainable AI**: Platt-calibrated probabilities, `HIGH/MEDIUM/LOW` confidence tags, per-cell **TreeSHAP** plain-language drivers, and `/api/v1/history` SQLite sparkline.
* **Honest Model & Source Observability**: `/api/v1/model-status`, single-click **Details & Data Provenance** popover (`SAMPLE DATA` / `Waking server` / `LIVE`), and SQLite alert approve/reject + audit log (`Dispatch is not enabled (prototype)`).

> ⚠️ **Research Prototype Disclaimer**: Training labels in `ml_models/nilgiris_landslide_dataset.xlsx` and `xgb_training_data.csv` are synthetic/illustrative proxies rather than verified GSI/NDMA field records. Do not use this prototype for real emergency decisions; follow official IMD, NDMA, and District Administration advisories.

---

## 📊 Measured Model Performance & Benchmarks

All metrics below are generated reproducibly by [`ml_models/evaluate_and_train.py`](ml_models/evaluate_and_train.py) and logged in [`docs/metrics.md`](docs/metrics.md). **Label Provenance:** `SYNTHETIC FALLBACK` (rule-derived proxy; no GSI/Copernicus file in `ml_models/data/`).

| Benchmark | Measured Result (95% Bootstrap CI) | Notes |
|---|---|---|
| **Spatial `GroupKFold` (4 Nilgiris zones, 12 features)** | **XGBoost:** F1 `0.590 [0.546, 0.632]`, ROC-AUC `0.846 [0.826, 0.867]`<br>**LogReg (12f):** F1 `0.611 [0.575, 0.646]`, ROC-AUC `0.889 [0.871, 0.904]`<br>**Random Forest (12f):** F1 `0.562 [0.514, 0.603]`, ROC-AUC `0.845 [0.823, 0.865]`<br>**LogReg (rain+soil):** F1 `0.551 [0.512, 0.587]`, ROC-AUC `0.794 [0.766, 0.819]` | Evaluated on synthetic Nilgiris proxy labels (`n=2,018`), holding out entire geographic zones |
| **Temporal + Station Ablation (`Train/Val/Test` by time, `n=76` test)** | **LogReg (rain+soil):** F1 `0.900 [0.737, 1.000]`, ROC-AUC `0.985`<br>**Random Forest (rain+soil+elev):** F1 `0.842 [0.615, 1.000]`, ROC-AUC `0.997`<br>**XGBoost (rain+soil+elev):** F1 `0.842 [0.615, 1.000]`, ROC-AUC `0.945`<br>**LSTM Only:** F1 `0.286 [0.000, 0.516]`, ROC-AUC `0.663`<br>**Val-Selected Ensemble (`0.00 LSTM + 1.00 XGB`):** F1 `0.842`, ROC-AUC `0.945` | Uses real station `Elevation_m` only (unknown terrain dropped, not fabricated); ensemble weight selected on Validation split only |
| **Real vs Synthetic (`Open-Meteo 2018–2025` + `events_real.csv`)** | **2024–2025 Test (`0` verified in-district pos):** `insufficient positives` (`< 5` positives)<br>**In-sample (`train`, `2019-08-09 Ooty`):** `0.9933` (`100.0%`, memorisation only)<br>**Out-of-sample (`val`, `2023-11-23 Coonoor`):** `17.80 mm` rain, `0.0006` prob (`93.4%` / 93rd percentile; `6,848` raw days → `6,624` seqs, `2` verified `yes` positives) | `partial` (`2019-08-08 Ooty`) and `out_of_district` (Wayanad 2024) excluded from positive labels; single-point grid & no negative audit (`ml_models/data/events_real.csv`) |
| **CPU Inference Latency** (measured local) | **LSTM `1.25 ms`**, **XGBoost (1 cell) `3.07 ms`**, **XGBoost (500 cells) `3.81 ms`** | Excludes uncached external OSM/DEM/Open-Meteo HTTP calls |

---

## ⚡ Key Features

### 1. 🚨 Pulsing Danger Zones & Hazard Radar Beacons
* **Active Danger Visualization**: High and Critical flood polygons physically blink on the map using pure CSS hardware-accelerated animations (`danger-pulse-critical`), removing ambiguity for emergency teams.
* **Aviation-Grade Warning Beacons**: Animated shockwave pings mark verified danger hotspots (e.g., Coonoor Ghat gorge, Kallar lowlands).
* **High-Tech HUD Popups**: One-click inspection of any cell reveals stream distance, terrain elevation, slope angle, 24h rainfall, and immediate evacuation guidance.

### 2. 🧠 Interactive AI Scenario Predictor
* **Simulate What-If Emergencies**: Responders can input custom variables or slide through parameters:
  * **24h Cumulative Rainfall** ($0 - 500\text{ mm}$)
  * **Topsoil Moisture Saturation** ($0 - 100\%$)
  * **Terrain Elevation** ($200 - 2,650\text{ m}$)
  * **Hillside Slope Gradient** ($0 - 60^\circ$)
  * **Distance to Drainage / River** ($10 - 2,500\text{ m}$)
  * **Urban Impervious Density** ($0 - 100\%$)
* **Instant Benchmark Presets**: One-click scenarios for *Coonoor Ghat Flash Flood*, *Kallar Basin Overflow*, *Ooty Urban Waterlogging*, *Nilgiris Cloudburst*, and *Dry Baseline*.
* **Dual-Validation Engine**: Real-time client-side neural formulation verified against `POST /api/v1/predict/custom`.

### 3. 📊 Executive Disaster Intelligence Briefing (Risk Summary)
* **Comprehensive District Dashboard**:
  * **Overall District Risk Index** (e.g., `82 / 100 - CRITICAL DANGER`).
  * **4-Card Vital Metrics**: Peak 24h rainfall, soil saturation %, vulnerable population count, active shelter beds.
  * **Spatial Risk Distribution Bar**: Visual breakdown of critical, high, medium, and low cells.
  * **Settlement Vulnerability Table**: Prioritized ranking of vulnerable villages (Coonoor, Kallar, Ketti, Kotagiri, Ooty).
  * **Actionable SOP Checklist**: Prototype response checklist for local preparedness, evacuation staging, and road-closure coordination.

### 4. 🧭 Precision Map Keys & Legend
* Exact probability brackets with impact definitions:
  * **CRITICAL ($\ge 85\%$)**: Severe flash flood & landslide hazard. Immediate evacuation.
  * **HIGH ($65\% - 84\%$)**: Deep water inundation & slope instability. Rescue standby.
  * **MEDIUM ($45\% - 64\%$)**: Drainage overflow & saturated soil. Precautionary watch.
  * **LOW ($25\% - 44\%$)**: Minor runoff accumulation. Normal monitoring.
  * **MINIMAL ($< 25\%$)**: Safe elevated terrain. No active hazard.
* Live danger blinking status and dynamic gradient bars for Rainfall (`mm/h`), Wind (`km/h`), and Soil Moisture (`%`).

### 5. 🛰️ Historical Flood Reference Archive (Illustrative Overlays)
* Curated reference records citing ISRO Bhuvan, GSI Bhukosh, ESA Copernicus EMS, and NASA Earthdata (with illustrative map polygons):
  * **The Nilgiris Cloudburst & Landslides (Nov 2009)**: Cartosat-1 / IRS-P6 reference (pre-Sentinel-1 era).
  * **Chennai Historic Floods (Dec 2015)**: Sentinel-1A SAR / ESA Copernicus reference.
  * **Kerala Great Deluge (Aug 2018)**: Copernicus EMS (EMSR304) / ISRO Bhuvan reference.
  * **Assam Brahmaputra Inundation (July 2020)**: ISRO Bhuvan DMSP / Sentinel-1 reference.
  * **Yamuna Delhi Floods (July 2023)**: Sentinel-1B / Sentinel-2 reference.

### 6. ⚡ Immediate Baseline Render (Cold-Start Mitigation)
* Displays a pre-seeded Nilgiris sample dataset (`baselineData.js`) immediately on page load while live backend requests complete in the background.

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    subgraph INGESTION["1. Open Data Ingestion Layer"]
        A1["Open-Meteo & IMD\n(Live 24h Rainfall & Wind)"]
        A2["NASA GPM & RainViewer\n(Doppler Radar Telemetry)"]
        A3["OpenTopography SRTM\n(Digital Elevation & Slope)"]
        A4["OpenStreetMap / OSMnx\n(Rivers, Roads, Hospitals, Shelters)"]
        A5["SoilGrids / ISRIC\n(Soil Moisture & Permeability)"]
    end

    subgraph GRID["2. Adaptive Spatial Engine"]
        B1["Dynamic 150m x 150m Vector Grid\n(Shapely + GeoPandas)"]
    end

    subgraph AI["3. Dual-Stream Neural Ensemble"]
        C1["LSTM Recurrent Forecaster\n(Informational Temporal Trend)\nWeight: 0.00 (validation-selected)"]
        C2["XGBoost Geospatial Classifier\n(Terrain & Slope Susceptibility)\nWeight: 1.00 (Platt-calibrated)"]
        C3["U-Net Segmentation\n(SAR/optical imagery, optional)"]
    end

    subgraph GIS["4. Spatial Fusion & Decision Engine"]
        D1["FloodRiskFusion\n(Spatial Intersects & Impact Overlay)"]
        D2["DecisionEngine\n(P95 District Severity Score)"]
        D3["Evacuation Router\n(Nearest Safe Shelter Heuristic)"]
        D4["Alert Drafting (Dispatch Integration Planned)"]
    end

    subgraph OUTPUT["5. Command Delivery"]
        E1["HydraMind Web Dashboard\n(React 18 + Leaflet + Vite)"]
        E2["Citizen Mobile Dispatch API\n(FastAPI GeoJSON REST Endpoints)"]
    end

    INGESTION --> GRID
    GRID --> AI
    AI --> GIS
    GIS --> OUTPUT
```

---

## 🔬 AI Multi-Model Ensemble

HydraMind avoids monolithic black-box models by using **late decision-level fusion**. Each model addresses a distinct physical dimension of the disaster:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       HYDRAMIND NEURAL ENSEMBLE                             │
├──────────────────┬────────────────────────────┬─────────────────────────────┤
│ Model            │ Input Dimensions           │ Primary Operational Role    │
├──────────────────┼────────────────────────────┼─────────────────────────────┤
│ 1. Keras LSTM    │ Past 7-day precipitation   │ WHEN: Temporal rainfall     │
│    Forecaster    │ sequence + soil moisture   │ trend component (NumPy/h5py)│
├──────────────────┼────────────────────────────┼─────────────────────────────┤
│ 2. XGBoost       │ Rain forecast + DEM slope  │ HOW LIKELY: Cell-by-cell    │
│    Classifier    │ + river dist + soil clay%  │ flood susceptibility (0-1)  │
├──────────────────┼────────────────────────────┼─────────────────────────────┤
│ 3. PyTorch U-Net │ SAR/optical imagery        │ WHERE: Optional pixel mask  │
│    Segmentor     │ (optional, model absent)   │ (fallback when unet.pt N/A) │
└──────────────────┴────────────────────────────┴─────────────────────────────┘
```

### Mathematical Formulation

Production ensemble weights are loaded at startup from [`backend/models/ensemble_weights.json`](backend/models/ensemble_weights.json) (generated by `ml_models/evaluate_and_train.py` on the validation split only, currently $w_{\text{lstm}} = 0.00, \; w_{\text{xgb}} = 1.00$):

$$P_{\text{flood}} = \operatorname{clip}\left( w_{\text{lstm}} \cdot S_{\text{lstm}} + w_{\text{xgb}} \cdot S_{\text{xgb\_calibrated}}, \; 0.0, \; 1.0 \right)$$

$$\text{where } w_{\text{lstm}} = 0.00, \quad w_{\text{xgb}} = 1.00 \quad (\text{selected on validation; } S_{\text{lstm}} \text{ reported as informational } \texttt{temporal\_trend})$$

The **Landslide Susceptibility Index ($I_{\text{landslide}}$)** incorporates gravitational shear stress and pore-water saturation:

$$I_{\text{landslide}} = \operatorname{clip}\left( 0.45 \cdot \frac{\theta_{\text{slope}} - 10^\circ}{35^\circ} + 0.35 \cdot M_{\text{soil}} + 0.20 \cdot \frac{R_{24\text{h}}}{300\text{ mm}}, \; 0.0, \; 1.0 \right)$$

---

## 🎛️ Interactive AI Predictor (REST Endpoint)

In addition to the interactive UI sliders, developers and emergency agencies can query the simulation engine programmatically:

### Request: `POST /api/v1/predict/custom`

```bash
curl -X POST "http://localhost:8000/api/v1/predict/custom" \
  -H "Content-Type: application/json" \
  -d '{
    "rainfall_24h_mm": 185.0,
    "soil_moisture_pct": 88.0,
    "elevation_m": 1350.0,
    "slope_deg": 32.0,
    "dist_to_river_m": 75.0,
    "urban_density_pct": 55.0,
    "district": "Nilgiris"
  }'
```

### Response: `200 OK`

```json
{
  "flood_probability": 0.812,
  "risk_level": "HIGH",
  "landslide_susceptibility": 0.742,
  "estimated_inundation_m": 1.48,
  "time_to_surge_hours": 2.2,
  "weights_source": "validation_selected_synthetic",
  "calibration_applied_to": "xgboost_only",
  "temporal_trend": {
    "lstm_probability": 0.765,
    "informational_only": true
  },
  "ensemble_breakdown": {
    "lstm_temporal_risk": 0.765,
    "xgboost_spatial_risk": 0.837,
    "weights": { "lstm": 0.0, "xgboost": 1.0 },
    "weights_source": "validation_selected_synthetic"
  },
  "recommended_action": "High flood alert. Preposition rescue teams and monitor bridges.",
  "timestamp": "2026-10-29T13:29:31.805735+00:00"
}
```

---

## 📡 API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Health check & uptime status |
| `GET` | `/api/v1/risk-map/{district}` | Fast 150m grid risk map with in-memory caching |
| `POST` | `/api/v1/predict?district_name={d}` | Full AI prediction pipeline (LSTM + XGBoost + optional U-Net) |
| `POST` | `/api/v1/predict/custom` | **Custom input scenario simulation** with custom rain, slope & soil |
| `GET` | `/api/v1/current-conditions/{lat}/{lon}`| Point-level live weather, wind vector & soil saturation |
| `GET` | `/api/v1/infrastructure-risk?lat=&lon=` | Lifeline assets (hospitals, schools, fire stations) at risk |
| `GET` | `/api/v1/evacuation-route?village={v}` | Graph-computed shortest safe route to nearest relief shelter |
| `GET` | `/api/v1/model-status` | Reports `loaded` vs `fallback` status for XGBoost, LSTM, and U-Net |
| `GET` | `/api/v1/alerts` | Drafted alerts stored in memory |
| `POST` | `/api/v1/alerts/send` | Alert drafting (requires `X-API-Key`, rate-limited; dispatch integration planned) |
| `GET` | `/api/v1/villages/{district}` | Village-by-village population exposure & risk scores |

---

## 🛠️ Tech Stack

```
Frontend:            React 18  •  Leaflet / React-Leaflet  •  Vite  •  Custom CSS HUD
Backend:             FastAPI  •  Uvicorn  •  Pydantic v2  •  Asyncio
AI / ML:             Keras LSTM (NumPy/h5py runtime)  •  XGBoost  •  Scikit-Learn  •  PyTorch U-Net (optional)
Geospatial (GIS):    GeoPandas  •  Shapely  •  OSMnx  •  Rasterio  •  PyProj
Data Ingestion:      Open-Meteo  •  RainViewer  •  OpenTopography  •  SoilGrids
DevOps / Cloud:      Docker  •  Render Web Services  •  Vercel
```

---

## 🚀 Quick Start Guide

### Prerequisites
* Python 3.11 (Render production runtime; CI also tests 3.11 & 3.12)
* Node.js 18+ and npm
* Git

### Option 1: Local Full-Stack Development

```bash
# 1. Clone the repository
git clone https://github.com/Dhanuskarthi/Hydramind.git
cd Hydramind

# 2. Setup and run Backend
cd backend
python -m venv venv
# Windows:
.\venv\Scripts\activate
# Linux / macOS:
source venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

```bash
# 3. Setup and run Frontend (in a new terminal)
cd frontend
npm install
npm run dev
```

* **Frontend Dashboard**: `http://localhost:5173` (or `http://localhost:3000`)
* **Interactive OpenAPI Swagger Docs**: `http://localhost:8000/docs`

---

### Option 2: Production Single-Service Deployment (Render / Multi-Stage Docker)

Render and Docker use the root multi-stage [`Dockerfile`](Dockerfile) (Node 20 builds `frontend/dist/` and copies it into `python:3.11-slim` at `/app/static`), so `backend/static/` and `dist/` are never committed to Git:

```bash
# Build and run unified container locally (mirrors Render runtime)
docker build -t hydramind .
docker run -p 10000:10000 -e PORT=10000 hydramind
```

For manual local single-port testing without Docker, build `frontend/dist/` and copy it into the ignored `backend/static/` directory (or run `make build`), then start `uvicorn app.main:app --host 0.0.0.0 --port 10000`.

---

### Option 3: Instant Vercel Edge Deployment (Frontend & API Rewrites)

HydraMind includes pre-configured `vercel.json` files for zero-configuration, instant Vercel deployment:

1. **Import Repository**:
   - Go to [Vercel](https://vercel.com/new) and click **"Add New Project"**.
   - Select your GitHub repository: `https://github.com/Dhanuskarthi/Hydramind.git`.
2. **Auto-Detection**:
   - Vercel automatically detects `vercel.json` and Vite configuration.
   - Leave Root Directory as `.` (or set to `frontend` — both work seamlessly).
3. **Environment Variable (Optional)**:
   - Add `VITE_API_URL` pointing to your deployed backend (e.g. `https://hydramind.onrender.com`).
   - If omitted, Vercel automatically proxies `/api/*` to the backend via edge rewrites.
4. **Deploy**:
   - Click **Deploy**. Your dashboard will be live worldwide in seconds on Vercel's global CDN!

### v1.3 Feature Flags & Defaults (`backend/app/config.py`)

| Flag / Env Var | Default | Purpose |
|---|---|---|
| `ENABLE_ALERT_DISPATCH` | `false` | Keeps external alert dispatch disabled (draft/approve/reject audit only) |
| `REQUIRE_TWO_PERSON_APPROVAL` | `false` | Enforces `drafter != approver` when approving drafted alerts |
| `STACKING_ENABLED` | `false` | Experimental LSTM-into-XGBoost stacking (kept off until `>= 5` real test positives) |
| `UNET_ENABLED` | `false` | Optional CPU U-Net mask preview (`ml_models/unet/`); disabled without trained weights |
| `UNCERTAINTY_ENABLED` | `false` | Exposes calibrated split-conformal `probability_interval` (`conformal.json`; returns `"not calibrated"` if `n < 50`) |
| `ENABLE_BACKGROUND_REFRESH` | `true` | Periodic background weather/grid cache refresh |
| `DATABASE_URL` | `""` (unset) | Optional PostgreSQL URL; defaults to local SQLite (`storage_mode: "ephemeral"`) |

---

## 🎯 Case Study: The Nilgiris District, Tamil Nadu

The Nilgiris was selected as the flagship deployment benchmark due to its extreme topographic relief and vulnerability to Southwest and Northeast monsoons:

* **Topography**: Elevations ranging from $300\text{ m}$ (Kallar) to $2,637\text{ m}$ (Doddabetta Peak), with slope gradients exceeding $45^\circ$.
* **Vulnerable Corridors**:
  * **Coonoor Ghat (NH-181)**: High-velocity gorge flash runoff and rail line destabilization.
  * **Kallar Basin**: Low-elevation river backflow affecting agricultural settlements.
  * **Ooty Lake Depression**: Urban impervious runoff creating rapid street water stagnation.
  * **Kotagiri Slopes**: Tea plantation soil slip and mud debris flows.
* **Prototype Coverage**: Segments the district into an adaptive spatial grid (`baselineData.js` includes 148 sample cells for instant preview) and ranks priority settlements using `DecisionEngine`.

---

## 🌍 Alignment with United Nations SDGs

* **Goal 11: Sustainable Cities and Communities** (Target 11.5): Significantly reduce the number of deaths and people affected by water-related disasters.
* **Goal 13: Climate Action** (Target 13.1 & 13.3): Strengthen resilience and early warning capacity against climate-induced extreme weather.
* **Goal 3: Good Health and Well-being**: Protect lifeline health infrastructure by preemptively rerouting medical supply chains around flooded bridges.

---

## ⚠️ Limitations & Safety Notice

* **Research Prototype**: Not an official warning system. Follow IMD, NDMA, and District Administration alerts.
* **Training Labels**: Current ML metrics (`docs/metrics.md`) are measured on synthetic/illustrative Nilgiris proxy labels (`nilgiris_landslide_dataset.xlsx`) until verified GSI Bhukosh / Sentinel-1 labels are joined.
* **U-Net & Alert Dispatch**: `unet.pt` is absent (`unet: fallback`); `/api/v1/alerts/send` is authenticated alert drafting only (dispatch integration planned).
* **Mobile Scaffold**: `citizen_app/` is an unconnected Flutter starter template.

---

## 📚 Project Documentation & Portfolio Package

* [Mini Project Report](docs/mini_project_report.md) (Abstract, Literature Survey, Architecture, Evaluation, Testing)
* [Reproducible Model Metrics & Benchmarks](docs/metrics.md) (generated by `ml_models/evaluate_and_train.py`)
* [Data Sources & Label Provenance](ml_models/DATA_SOURCES.md)
* [Render Deployment Guide](docs/DEPLOY_RENDER.md)
* [Final Submission & Viva Checklist](docs/SUBMISSION_CHECKLIST.md)
* [Security & Threat Model](docs/SECURITY_THREAT_MODEL.md)
* [Presentation Outline & 3-Minute Demo Script](docs/presentation_and_demo.md)
* [35 Viva Questions & Answers](docs/viva_qa.md)
* [Engineering Case Study](docs/case_study.md)
* [Roadmap](docs/roadmap.md) & [Archived Audit Logs](docs/audit/README.md)

---

## 📄 License & Citation

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

```bibtex
@software{hydramind2026,
  title  = {HydraMind: District-Scale Flood and Landslide Risk Mapping Prototype},
  author = {Dhanuskarthi},
  year   = {2026},
  url    = {https://github.com/Dhanuskarthi/Hydramind},
  note   = {Research prototype v1.1 — not an official warning system}
}
```

---

<div align="center">
  <sub>Built with ❤️ for disaster resilience and life-saving early warning.</sub><br/>
  <strong>HydraMind Emergency Operations Intelligence • 2026</strong>
</div>

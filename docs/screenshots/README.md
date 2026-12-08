# HydraMind UI Before / After Screenshots (Round 5 Phase 3)

Captured locally via Playwright (`msedge` headless) against FastAPI (`uvicorn app.main:app`) + Vite (`npm run dev -- --port 5173`) at `1440×900`, `1024×768`, and `390×844` (mobile).

## Defects Found in Before-State (`before_*.png`)
1. **Mobile `390×844` (`before_390_phone.png`)**:
   - Top navbar clipped off-screen horizontally (`Risk Summary`, `AI Predictor`, `Archive`, `Layers` unreachable).
   - Multi-line safety banner covered the top of `Search world cities...`.
   - Right weather sidebar (`Wind / Rain, thunder / Temperature / Soil moisture`) overlapped the `Nilgiris / Wayanad / Chennai` quick-chips.
   - Bottom `Shelters & Telemetry`, `Precision Map Keys & Legend`, and `MODELS:` footer collided into one pile; font sizes were `< 12px` and tap targets `< 44px`.
2. **Tablet `1024×768` (`before_1024_live.png`)**:
   - Right-side `Simulation` toggle clipped off navbar; bottom `Shelters & Telemetry` and `Precision Map Keys & Legend` touched the `MODELS:` footer.
3. **Provenance & Honesty (`before_1440_waking.png`, `before_1440_summary.png`)**:
   - Navbar showed `"EOC"`, `"8 Hotspots"`, and `"Live EOC | Simulation"`.
   - Summary modal claimed `"Live AI Multi-Model Synthesis (LSTM + XGBoost + Sentinel SAR)"`, `"78,400 Vulnerable Citizens"`, and `"3,800 Bed Capacity Active"` without labelling indicative estimates or disabled U-Net.
   - Footer showed `UNET: offline` alongside `XGBOOST` and `LSTM` without showing the active ensemble weights (`0.00 LSTM / 1.00 XGBoost (synthetic-val)`).
   - `AlertPanel` was not surfaced in the Summary modal and lacked `status` (`draft`/`approved`/`rejected`), reviewer/timestamp, and `"Dispatch is not enabled (prototype)"`.
   - Local Vite dev server lacked `/api` and `/health` proxy in `frontend/vite.config.js`.

## After-State Fixes (`after_*.png`)
- **`after_1440_waking.png` / `after_1440_live.png`**:
  - Clean 3-state banner (`waking` / `offline` with Retry button / `live` with IST timestamp + weights) plus persistent `"Research prototype, not an official warning system"` disclaimer.
  - Navbar updated to `HYDRAMIND PROTOTYPE`, `Risk Map`, `Summary & Alerts (2 Drafts)`, `AI Simulator`, `Archive`, `Layers`.
  - Footer shows `U-Net: disabled (no weights)` with explanatory tooltip and `Weights: 0.00 LSTM / 1.00 XGBoost (synthetic-val)`.
  - Added loading indicator (`Updating Nilgiris terrain grid...`) and unsupported-district notice (`getUnsupportedDistrictMessage`).
- **`after_1440_summary.png`**:
  - Summary header labelled `RESEARCH PROTOTYPE SUMMARY`; population/shelter cards labelled `Indicative district estimate` / `Indicative capacity`; integrated `AlertPanel` showing draft status, reviewer, timestamp, and `"Dispatch is not enabled (prototype)"`.
- **`after_1024_live.png` & `after_390_phone.png`**:
  - Responsive scrollable nav (`min-height: 44px` tap targets), zero page-level horizontal overflow (`scrollWidth: 390 === innerWidth: 390`), search bar and quick-chips cleared from banner and right sidebar, bottom `Shelters & Telemetry`, `.precision-legend-box`, and `.model-status-footer` separated cleanly.

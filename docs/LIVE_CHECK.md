# Live Deployment Verification Report

- **Check timestamp:** `2026-12-08 22:51–22:54 IST`
- **Production Frontend (Vercel):** `https://hydramind-enkn.vercel.app/` (serves the React/Vite UI and rewrites `/health` and `/api/*` to Render)
- **Production Backend (Render):** `https://hydramind.onrender.com` (native Python service serving the FastAPI API only; `frontend_bundle: false`, `storage_mode: "ephemeral"`)

---

## 1. Render Backend Probes (`https://hydramind.onrender.com`)

| Endpoint | Condition | Latency | HTTP | Observed Response / Headers |
|---|---|---:|---:|---|
| `GET /health` | Prior cold start (`19:16 IST`) | `48.52 s` | `200` | `{"status":"ok","frontend_bundle":false,"storage_mode":"ephemeral"}` |
| `GET /health` | Warm (`22:52 IST`) | `122 ms` | `200` | `{"status":"ok","frontend_bundle":false,"storage_mode":"ephemeral"}` |
| `POST /api/v1/predict?district_name=Nilgiris` (`Origin: https://hydramind-enkn.vercel.app`) | Warm (`22:52 IST`) | `4.67 s` | `200` | `1,994,895` bytes; `Access-Control-Allow-Origin: https://hydramind-enkn.vercel.app` |

### CORS, Persistence & Runtime Notes
- `backend/app/config.py` sets `ALLOWED_ORIGINS` default to `https://hydramind-enkn.vercel.app,https://hydramind.onrender.com`; `backend/app/main.py` strips entries and excludes `"*"`.
- `storage_mode: "ephemeral"` is active on Render free tier: SQLite prediction history and drafted alerts reset on redeploy/restart.
- Switching Render to Docker (`Runtime=Docker`, `Dockerfile Path=./Dockerfile`, env vars per `docs/DEPLOY_RENDER.md`) is optional; while Render runs native Python, Vercel serves the UI and Render serves the API only.

---

## 2. Vercel Frontend & Proxy Probes (`https://hydramind-enkn.vercel.app/`)

| Check | Status | Observed Result |
|---|---|---|
| `GET /` | `200` | Serves `index-BTdxn6te.js` & `index-kZkrjInE.css` |
| `GET /health` (via Vercel rewrite) | `200` | `{"status":"ok","frontend_bundle":false,"storage_mode":"ephemeral"}` |
| Headless Edge (`1440×900`, [`live_vercel_round6_p2.png`](./screenshots/live_vercel_round6_p2.png)) | Rendered | Banner: `LIVE BACKEND \| Updated 10:48 pm IST \| Weights: 0.00 LSTM / 1.00 XGBoost (synthetic-val) \| Research prototype, not an official warning system...` |
| Browser console errors (`console.error`) | `0` | `[]` |
| Failed HTTP responses (`status >= 400`) | `0` | `[]` |

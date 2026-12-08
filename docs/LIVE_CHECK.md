# Live Deployment Verification Report

- **Check timestamp:** `2026-12-08 19:16–19:20 IST`
- **Production Frontend (Vercel):** `https://hydramind-enkn.vercel.app/`
- **Production Backend (Render):** `https://hydramind.onrender.com`
- **Deployment Architecture Status:** Render is currently running as a **native Python web service** (`frontend_bundle: false`, `model_dir: "/opt/render/project/src/backend/models"`), not the root `Dockerfile` (`frontend_bundle: true` applies only if Render Runtime is switched to Docker). Vercel serves the static React/Vite frontend and rewrites `/api/*` to Render.

---

## 1. Render Backend Probes (`https://hydramind.onrender.com`)

| Endpoint | Condition | Latency | HTTP | Observed Response / Headers |
|---|---|---:|---:|---|
| `GET /health` | Cold start (after idle sleep) | `48.52 s` | `200` | `{"status":"ok","frontend_bundle":false,"storage_mode":"ephemeral"}` |
| `GET /health` | Warm | `639 ms` | `200` | `{"status":"ok","frontend_bundle":false,"storage_mode":"ephemeral"}` |
| `GET /api/v1/model-status` | Warm | — | `200` | `{"xgboost":"loaded","xgboost_calibrated":true,"lstm":"loaded","unet":"fallback","model_dir":"/opt/render/project/src/backend/models"}` |
| `POST /api/v1/predict?district_name=Nilgiris` | First uncached call | `> 30.5 s` (timed out at 30 s client limit) | — | Timed out during cold uncached grid/telemetry fetch |
| `POST /api/v1/predict?district_name=Nilgiris` (`Origin: https://hydramind-enkn.vercel.app`) | Warm cached call | `5.14 s` | `200` | `2,171,426` bytes; `Access-Control-Allow-Origin: https://hydramind-enkn.vercel.app` |

### CORS & Persistence Notes
- `backend/app/config.py` defaults `ALLOWED_ORIGINS` to `https://hydramind-enkn.vercel.app,https://hydramind.onrender.com`, and `backend/app/main.py` strips entries and excludes `"*"`.
- Live `/predict` confirmed `Access-Control-Allow-Origin: https://hydramind-enkn.vercel.app`.
- `/health` confirmed `storage_mode: "ephemeral"` — SQLite prediction history and drafted alerts reset on Render redeploy/restart (documented free-tier trade-off).

---

## 2. Vercel Frontend & Proxy Probes (`https://hydramind-enkn.vercel.app/`)

| Check | Latency / Status | Observed Result |
|---|---|---|
| `GET /` | `200` (`785` bytes HTML) | App shell loads immediately |
| `GET /api/v1/model-status` (via Vercel rewrite) | `200` | `{"xgboost":"loaded","xgboost_calibrated":true,"lstm":"loaded","unet":"fallback","model_dir":"/opt/render/project/src/backend/models"}` |
| Headless Edge (`1440×900`, [`live_vercel_1440.png`](./screenshots/live_vercel_1440.png)) | Rendered | Banner: `LIVE API • last updated 19:19 IST` + `Research prototype. Not an official warning system. Follow IMD/NDMA/district administration alerts.` |
| Browser console check | 2 errors | Two `404` resource responses logged in console during page load (e.g. missing favicon/optional asset) |

> **Deployment sync note:** At verification time (`19:19 IST`), local Round 5 commits (`21e62b3`, `f3bb12a`, `a1939aa`) had not yet been pushed to `origin/main`, so the live Vercel screenshot reflects the prior deployed UI (`EOC` header) while local Phase 3 screenshots (`docs/screenshots/after_*.png`) verify the updated Round 5 UI.

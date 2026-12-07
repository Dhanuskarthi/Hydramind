# HydraMind Live Deployment Verification (`docs/LIVE_CHECK.md`)

**Verification Timestamp:** `2026-12-07 18:00:13 – 18:00:43 IST`  
**Frontend URL:** `https://hydramind-enkn.vercel.app/`  
**Backend URL:** `https://hydramind.onrender.com`

---

## 1. Exact Checks & Observed Results

| Check | Method & URL | Observed Status & Latency | Response / Notes | Result |
|---|---|---|---|---|
| Render Health (1st probe, awake) | `GET https://hydramind.onrender.com/health` | `HTTP 200` (`1,894.5 ms`) | `{"status":"ok","frontend_bundle":false}` | **PASS** *(see Diagnosis #1)* |
| Render Health (2nd probe, warm) | `GET https://hydramind.onrender.com/health` | `HTTP 200` (`381.8 ms`) | `{"status":"ok","frontend_bundle":false}` | **PASS** |
| Render Model Status | `GET https://hydramind.onrender.com/api/v1/model-status` | `HTTP 200` (`325.0 ms`) | `{"xgboost":"loaded","xgboost_calibrated":true,"lstm":"loaded","unet":"fallback","model_dir":"/opt/render/project/src/backend/models"}` | **PASS** |
| Render Risk Map (uncached) | `GET https://hydramind.onrender.com/api/v1/risk-map/Nilgiris` | `HTTP 200` (`22,340.7 ms`) | GeoJSON `FeatureCollection` returned | **PASS** |
| Render Full Predict (1st) | `POST https://hydramind.onrender.com/api/v1/predict?district_name=Nilgiris` | `HTTP 200` (`2,786.6 ms`) | `The Nilgiris` payload, `weights_source: "validation_selected"` | **PASS** |
| Render Full Predict (2nd warm) | `POST https://hydramind.onrender.com/api/v1/predict?district_name=Nilgiris` | `HTTP 200` (`2,036.6 ms`) | Warm cache/grid response | **PASS** |
| Vercel Frontend HTML | `GET https://hydramind-enkn.vercel.app/` | `HTTP 200` (`523.5 ms`) | `<title>` present, Vite bundle served | **PASS** |
| Vercel `/api/*` Rewrite Proxy | `GET https://hydramind-enkn.vercel.app/api/v1/model-status` | `HTTP 200` (`630.8 ms`) | Proxies cleanly to Render (`xgboost: loaded, lstm: loaded`) | **PASS** |
| Render Direct CORS Preflight | `OPTIONS https://hydramind.onrender.com/api/v1/predict` (`Origin: https://hydramind-enkn.vercel.app`) | `HTTP 400` (`ACAO: None`) | Blocked because `ALLOWED_ORIGINS` on Render defaults to localhost only | **WARN** *(see Diagnosis #2)* |

### Browser Verification Note
- Automated headless Chrome DevTools (`chrome://inspect/#remote-debugging`) was not enabled in this environment (`ENOENT DevToolsActivePort`), so automated DOM/console timing could not attach.
- Visual verification from the live `https://hydramind-enkn.vercel.app/` session confirms the map renders immediately with `baselineData.js` (`DEMO / SAMPLE DATA` + `Server waking up...` when Render is sleeping), and transitions to `LIVE API • ... IST` with `XGBOOST: loaded | LSTM: loaded | UNET: fallback` once Render responds.

---

## 2. Diagnoses & Recommended Fixes

1. **`frontend_bundle: false` on Render (`/health`):**
   - `model_dir` is `/opt/render/project/src/backend/models`, indicating Render is currently running as a native Python service rather than the root multi-stage [`Dockerfile`](../Dockerfile).
   - **Impact:** None for Vercel (`https://hydramind-enkn.vercel.app/`), which serves the frontend and proxies `/api/*` to Render. If you also want `https://hydramind.onrender.com/` to serve the UI directly, switch Render **Runtime** to `Docker` per [`docs/DEPLOY_RENDER.md`](DEPLOY_RENDER.md).
2. **Direct Cross-Origin CORS (`HTTP 400` for `Origin: https://hydramind-enkn.vercel.app`):**
   - **Impact:** None while using Vercel's same-origin `/api/*` rewrite (`vercel.json`). However, if `VITE_API_URL` is ever pointed directly at `https://hydramind.onrender.com` (e.g. if Vercel proxy times out on >25s cold starts), browsers will block the request unless `ALLOWED_ORIGINS` on Render includes `https://hydramind-enkn.vercel.app`.
   - **Proposed fix (Phase 2):** Add `https://hydramind-enkn.vercel.app` to Render `ALLOWED_ORIGINS` (and/or default `ALLOWED_ORIGINS` in `backend/app/config.py`).

---

## 3. Final Pre-Submission Pass (`2026-12-07 20:48:44 – 20:48:45 IST`)

```text
[2026-12-07 20:48:44 IST] Render /health -> HTTP 200 (830.3 ms) | {"status":"ok","frontend_bundle":false}
[2026-12-07 20:48:44 IST] Render /api/v1/model-status -> HTTP 200 (106.7 ms) | {"xgboost":"loaded","xgboost_calibrated":true,"lstm":"loaded","unet":"fallback","model_dir":"/opt/render/project/src/backend/models"}
[2026-12-07 20:48:45 IST] Vercel / -> HTTP 200 (824.0 ms) | <!doctype html> <html lang="en"> ...
[2026-12-07 20:48:45 IST] Vercel proxy /api/v1/model-status -> HTTP 200 (345.4 ms) | {"xgboost":"loaded","xgboost_calibrated":true,"lstm":"loaded","unet":"fallback","model_dir":"/opt/render/project/src/backend/models"}
```
*(Note: `storage_mode: "ephemeral"` in `/health` and default `ALLOWED_ORIGINS` will take effect on Render as soon as local commits `f66e3b9`+ are pushed.)*

# Live Deployment Verification Report

- **Latest Check Timestamp:** `2026-12-20 12:20 IST`
- **Production Frontend (Vercel):** `https://hydramind-enkn.vercel.app/` (serves the React/Vite UI and rewrites `/health` and `/api/*` to Render)
- **Production Backend (Render):** `https://hydramind.onrender.com`

---

## 1. Observed Results (`2026-12-20 12:20 IST`)

| Target | Observed Result | Notes |
|---|---|---|
| `GET https://hydramind-enkn.vercel.app/` | **HTTP `200`** | Serves live `v1.3` bundle (`index-CQdwliPa.js`, `index-CiyVqRRE.css`) |
| `GET https://hydramind.onrender.com/health` (`curl`) | **Not reachable from this environment (`HTTP 429` / Cloudflare challenge)** | Verify manually in a real browser |
| `GET https://hydramind.onrender.com/api/v1/model-status` (`curl`) | **Not reachable from this environment (`HTTP 429` / Cloudflare challenge)** | Verify manually in a real browser |

### Manual Verification Steps Required Before Release
1. Open `https://hydramind.onrender.com/health` in a browser (allow `~30–60 s` if asleep) and record cold vs warm timing; confirm `storage_mode: "ephemeral"`, `feedback_storage: "ephemeral"`, and `thresholds_status: "default (not tuned)"`.
2. Open `https://hydramind.onrender.com/api/v1/model-status` and confirm `xgboost: "loaded"` and `lstm: "loaded"`.
3. Open `https://hydramind-enkn.vercel.app/` on desktop and a phone after Render has been idle: verify `SAMPLE DATA` / `Waking server` transitions to `LIVE`, `EN / தமிழ்` toggle works, `Feedback` modal opens, and browser DevTools console shows `0` errors.

---

## 2. Prior Baseline Check (`2026-12-08 22:51–22:54 IST`, `v1.2`)

| Endpoint | Condition | Latency | HTTP | Observed Response |
|---|---|---:|---:|---|
| `GET /health` | Cold start (`19:16 IST`) | `48.52 s` | `200` | `{"status":"ok","frontend_bundle":false,"storage_mode":"ephemeral"}` |
| `GET /health` | Warm (`22:52 IST`) | `122 ms` | `200` | `{"status":"ok","frontend_bundle":false,"storage_mode":"ephemeral"}` |
| `POST /api/v1/predict?district_name=Nilgiris` | Warm (`22:52 IST`) | `4.67 s` | `200` | `Access-Control-Allow-Origin: https://hydramind-enkn.vercel.app` |
| `GET https://hydramind-enkn.vercel.app/` | Headless Edge (`1440×900`) | — | `200` | `console_errors=0`, `http_errors=0` (`live_vercel_round6_p2.png`) |

# Deploying HydraMind on Render

The root [`Dockerfile`](../Dockerfile) (multi-stage: `node:20-alpine` frontend build → `python:3.11-slim` backend runtime) is the **only** production build path. `backend/static/` and `frontend/dist/` are gitignored and built inside Docker at deploy time.

---

## 1. Render Web Service Settings

| Setting | Exact Value |
|---|---|
| **Runtime** | `Docker` |
| **Root Directory** | `.` (repo root) |
| **Dockerfile Path** | `./Dockerfile` |
| **Health Check Path** | `/health` |
| **Instance Type** | Free (512 MB RAM; TensorFlow/PyTorch excluded from runtime image) |

### Environment Variables

| Variable | Example / Recommended Value | Purpose |
|---|---|---|
| `ALERT_API_KEY` | `<strong-random-secret>` | Required for `POST /api/v1/alerts/send`, `/approve`, `/reject` |
| `ALLOWED_ORIGINS` | `https://hydramind-enkn.vercel.app,https://hydramind.onrender.com` | Explicit CORS origins (wildcards stripped) |
| `GRID_CACHE_DIR` | `/app/cache/grids` (or `/var/data/cache/grids` with persistent disk) | Static OSM + DEM GeoJSON grid cache & SQLite DB parent |
| `MODEL_DIR` | `/app/models` | Directory containing `flood_susceptibility.json`, `xgb_calibrator.json`, `ensemble_weights.json`, `flood_risk_lstm.keras`, `feature_scaler.joblib` |
| `ENABLE_ALERT_DISPATCH` | `false` | Keeps SMS/WhatsApp dispatch stub disabled by default |

---

## 2. Post-Deploy Verification Checklist

1. **`GET /`** — Confirm the web dashboard loads (with `SAMPLE DATA` / `LIVE` status pill).
2. **`GET /health`** — Confirm `{"status": "ok", "frontend_bundle": true}` (`frontend_bundle: false` indicates `static/` was not built into the image).
3. **`GET /api/v1/model-status`** — Confirm `xgboost: "loaded"`, `xgboost_calibrated: true`, `lstm: "loaded"`, `unet: "fallback"`.
4. **`GET /api/v1/districts`** — Confirm `The Nilgiris`, `Wayanad`, and `Chennai` are listed.

---

## 3. Ephemeral Disk & SQLite Persistence Note

On Render's free tier, the container filesystem is **ephemeral**: SQLite prediction history (`prediction_history`), drafted alerts (`alerts`), and `alert_audit_log` reset on every redeploy or container restart.

Two supported options:
1. **Attach a Render Persistent Disk** (e.g. mounted at `/var/data`) and set `GRID_CACHE_DIR=/var/data/cache/grids` (SQLite is stored in `GRID_CACHE_DIR`'s parent `/var/data/cache/hydramind.sqlite`).
2. **Accept ephemeral reset** for free-tier prototype demos and state this clearly in project limitations (as documented in `docs/mini_project_report.md`).

---

## 4. Optional Uptime Ping (Cold-Start Mitigation)

To reduce 30–60 s Render free-tier sleep delays during viva/demo windows, configure an external monitor (**UptimeRobot** or **cron-job.org**) to send:
- `GET https://hydramind.onrender.com/health` every **10 minutes**.

**Free-tier caveats (honest disclosure):**
1. Render's free tier provides **750 active instance-hours/month** (enough for one 24/7 service if no other free web services share the quota).
2. A new deploy or manual restart still triggers a full cold start (~30–60 s).
3. Keeping the container awake does **not** make SQLite persistent — a redeploy still resets ephemeral disk storage.

3. **Optional Free External Postgres (Neon / Supabase):**
   - Create a free-tier PostgreSQL project on **Neon** or **Supabase** and copy the connection string (`postgresql://user:pass@host/db?sslmode=require`).
   - Set `DATABASE_URL` in Render Environment Variables to switch both `storage_mode` (`"persistent"`) and `feedback_storage` (`"postgres"`) without a paid Render disk.
   - Run a migration dry-run first:
     ```powershell
     .\backend\venv\Scripts\python.exe scripts/migrate_sqlite_to_postgres.py --dry-run
     ```
   - *(SQLite remains the zero-config default when `DATABASE_URL` is unset.)*

## Feedback Durability (Export Before Every Redeploy)

- By default (`/health` reports `feedback_storage: "ephemeral"`), citizen/planner feedback is stored in SQLite on Render's ephemeral disk and **is lost on every redeploy or restart**.
- **Export before every redeploy** using either:
  1. Authenticated CSV download:
     ```bash
     curl -H "X-API-Key: $ALERT_API_KEY" "https://hydramind.onrender.com/api/v1/feedback/export" -o feedback_backup.csv
     ```
  2. Local CLI export script:
     ```powershell
     .\backend\venv\Scripts\python.exe scripts/export_feedback.py --out feedback_backup.csv
     ```

# HydraMind v1.3 Final Verification Report

- **Timestamp:** `2026-12-20 12:22 IST` (`2026-12-20T06:52:00Z`)
- **Branch:** `v1.3-labels` (`v1.3` merged into `main`; `v1.2-submission` tag preserved for rollback)

---

## 1. Backend Lint & Flag Parity (`ruff` + `check_feature_flags.py`)

```text
$ .\venv\Scripts\ruff.exe check app tests ..\scripts
All checks passed!

$ .\venv\Scripts\python.exe ..\scripts\check_feature_flags.py
Feature flag parity OK (6 flags verified).
```

---

## 2. Backend & Frontend Tests (`pytest -v` + `node --test`)

> Locally (Python 3.9.25 with TensorFlow installed, `DATABASE_URL` unset): `64 passed, 1 skipped` (`test_postgres_parity_if_configured` skipped without `DATABASE_URL`). On CI environments without TensorFlow or Postgres (`ubuntu-latest`, Python 3.11/3.12): `63 passed + 2 skipped`.

```text
=========== 64 passed, 1 skipped, 19 warnings in 95.53s (0:01:35) ============
```

```text
ℹ tests 11
ℹ suites 0
ℹ pass 11
ℹ fail 0
ℹ duration_ms 517.3535
```

---

## 3. Frontend Production Build (`npm run build`)

```text
✓ 93 modules transformed.
dist/index.html                                  0.81 kB │ gzip:   0.49 kB
dist/assets/index-CiyVqRRE.css                  67.24 kB │ gzip:  12.59 kB
dist/assets/FeedbackModal-B1S8QdKc.js            3.32 kB │ gzip:   1.41 kB
dist/assets/RiskSummaryModal-HIURDA0l.js         8.66 kB │ gzip:   2.83 kB
dist/assets/SatelliteArchiveModal-C88mEHQw.js    8.67 kB │ gzip:   3.11 kB
dist/assets/AIPredictorModal-DYFCY9sn.js        14.98 kB │ gzip:   4.78 kB
dist/assets/index-CQdwliPa.js                  370.39 kB │ gzip: 115.76 kB
✓ built in 5.76s
```

---

## 4. UI, Accessibility & Mobile Verification (Playwright + `axe-core`)

```text
P8_AXE: []
P8_MOBILE_390: {"sw":390,"iw":390}
```

- Screenshots (`1440×900`, `1024×768`, `390×844`) saved under `docs/screenshots/`: `v13_p8_1024.png`, `v13_p8_1440_feedback.png`, `v13_p8_1440_tamil.png`, `v13_p8_390.png`.
- Tamil UI dictionary (`frontend/src/utils/i18n.js`) is marked in `docs/I18N_NOTES.md` as machine-translated and needing review by a native Tamil speaker.

---

## 5. Feature Flags & Defaults (`backend/app/config.py`)

| Flag / Env Var | Default | Status / Notes |
|---|---|---|
| `ENABLE_ALERT_DISPATCH` | `false` | Dispatch remains disabled; draft/approve/reject audit only |
| `REQUIRE_TWO_PERSON_APPROVAL` | `false` | Enforces `drafter != approver` when enabled |
| `STACKING_ENABLED` | `false` | Experimental; production remains `0.00 LSTM / 1.00 XGBoost` (`< 5` real test positives) |
| `UNET_ENABLED` | `false` | Optional CPU U-Net mask preview (`ml_models/unet/`); disabled without trained weights |
| `UNCERTAINTY_ENABLED` | `false` | Split-conformal `probability_interval` via `conformal.json` (`q_hat = 0.29634`, `n = 1,009` synthetic; `"not calibrated"` if `< 50`) |
| `ENABLE_BACKGROUND_REFRESH` | `true` | Periodic background weather/grid cache refresh |
| `DATABASE_URL` | `""` (unset) | Optional Postgres adapter; defaults to SQLite (`storage_mode: "ephemeral"`, `feedback_storage: "ephemeral"`) |

---

## 6. Security & Operations Checks

- **`npm audit --omit=dev`:** `found 0 vulnerabilities` (production runtime).
- **`npm audit` (dev/build tooling):** `4` vulnerabilities (`esbuild`, `vite`, `semver`, `source-map-js`; `vite@8` upgrade deferred).
- **`pip-audit`:** not installed in local Windows `venv` (tracked in `docs/SECURITY_THREAT_MODEL.md`).
- **Feedback export (`GET /api/v1/feedback/export`):** protected by `X-API-Key`; `POST /api/v1/feedback` rate-limited (`10 req/min`) with email/phone PII rejection (`422`).
- **Drift report (`scripts/drift_report.py`):** enforces `n_recent >= 30` (`insufficient_recent_data` when `n = 10`).

---

## 7. Unverified / Requires Manual Action Before Merge or Deploy

1. **GitHub Actions CI on `v1.3-dev`:** Confirm `backend` (Python `3.11` & `3.12`), `frontend` (Node `20`), and `flutter` (`3.29.0`) jobs are green on the Draft PR.
2. **Real-Data Collection (`ml_models/labels/events_real.csv`):** `56` rows validated (`6` `verified=yes`, `50` `partial`), with `50` `partial` rows queued in `ml_models/labels/verification_queue.csv` via `scripts/verify_labels_assist.py` and `scripts/apply_reviewed_labels.py`; `< 5` positives per split/district and `< 20` for tuned thresholds.
3. **U-Net Weights (`ml_models/unet/`):** Offline training pipeline is ready, but no Sen1Floods11/Sentinel-1 weights are trained or bundled.
4. **Native Tamil Review (`docs/I18N_NOTES.md`):** Static Tamil UI strings and SMS/WhatsApp dry-run templates need native-speaker review.
5. **Render Live Check (`docs/LIVE_CHECK.md`):** Vercel `/` returned `200` (`index-CQdwliPa.js`); Render `/health` & `/api/v1/model-status` returned `429` (Cloudflare challenge) to `curl` from this environment and require manual browser verification.

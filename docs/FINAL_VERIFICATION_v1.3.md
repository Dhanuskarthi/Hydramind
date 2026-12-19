# HydraMind v1.3 Final Verification Report

- **Timestamp:** `2026-12-19 23:22 IST` (`2026-12-19T17:52:19Z`)
- **Branch:** `v1.3-dev` (`v1.2-submission` / `main` untouched)

---

## 1. Backend Lint (`ruff`)

```text
$ .\venv\Scripts\ruff.exe check app tests ..\scripts
All checks passed!
```

---

## 2. Backend & Frontend Test Counts (`scripts/update_test_counts.py`)

> Locally (Python 3.9.25 with TensorFlow installed), all **56** backend items pass (`56 passed`). On CI environments without TensorFlow (`ubuntu-latest`, Python 3.11/3.12), `test_lstm_numpy_matches_live_keras_if_tf_installed` is skipped (`55 passed + 1 skipped`).

```text
Wrote docs/test_counts.json:
{
  "generated_at_utc": "2026-12-19T17:52:19.203387+00:00",
  "backend": {
    "passed": 56,
    "skipped": 0,
    "passed_without_tf": 55,
    "skipped_without_tf": 1
  },
  "frontend": {
    "passed": 11,
    "failed": 0
  }
}
```

---

## 3. Frontend Production Build (`npm run build`)

```text
✓ 93 modules transformed.
dist/index.html                                  0.81 kB │ gzip:   0.49 kB
dist/assets/index-CiyVqRRE.css                  67.24 kB │ gzip:  12.59 kB
dist/assets/FeedbackModal-Bzzv57se.js            3.04 kB │ gzip:   1.28 kB
dist/assets/RiskSummaryModal-BIKAaoPS.js         8.66 kB │ gzip:   2.83 kB
dist/assets/SatelliteArchiveModal-BB2pqTsm.js    8.67 kB │ gzip:   3.11 kB
dist/assets/AIPredictorModal-DrCRRQLk.js        14.98 kB │ gzip:   4.78 kB
dist/assets/index-EMxRH5hn.js                  370.29 kB │ gzip: 115.74 kB
✓ built in 4.75s
```

---

## 4. Phase 8 UI, Accessibility & Mobile Verification (Playwright + `axe-core`)

```text
P8_AXE: []
P8_MOBILE_390: {"sw":390,"iw":390}
```

- Screenshots saved under `docs/screenshots/`: `v13_p8_1024.png`, `v13_p8_1440_feedback.png`, `v13_p8_1440_tamil.png`, `v13_p8_390.png`.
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
| `DATABASE_URL` | `""` (unset) | Optional Postgres adapter; defaults to SQLite (`storage_mode: "ephemeral"`) |

### Round 9 Phase 1 Hardening
- **Conformal Calibration (`ml_models/calibrate_uncertainty.py`):** Computed `q_hat = 0.29634` (`alpha = 0.10`, held-out synthetic coverage `0.8969` on `n = 1,009`) and `q_hat = 0.231456` (`alpha = 0.20`, coverage `0.7978`); API never uses a hidden constant fallback.
- **Feedback Export & PII Guard (`backend/app/routers/feedback.py`):** `GET /api/v1/feedback/export` requires `X-API-Key`; `POST /api/v1/feedback` is rate-limited and rejects email/phone patterns (`422`).
- **Drift Report (`scripts/drift_report.py`):** Enforces `n_recent >= 30` before computing PSI/KS (`insufficient_recent_data` otherwise; no `"Monitor"` label on tiny samples).

---

## 6. Unverified / Requires Manual Action Before Merge or Deploy

1. **GitHub Actions CI on `v1.3-dev`:** Confirm `backend` (Python 3.11 & 3.12), `frontend` (Node 20), and `flutter` (3.29.0) checks turn green on the PR.
2. **Real-Data Collection (`ml_models/labels/`):** Only `2` verified (`yes`) real positives exist in `events_real.csv`; `ml_models/labels/` awaits real GSI Bhukosh / NDMA / Copernicus EMS events (`>= 20` needed for tuned risk thresholds; `>= 5` per split for real evaluation).
3. **U-Net Weights (`ml_models/unet/`):** Offline training pipeline is ready, but no Sen1Floods11/Sentinel-1 weights are trained or bundled.
4. **Native Tamil Review (`docs/I18N_NOTES.md`):** Static Tamil UI strings and SMS/WhatsApp dry-run templates need native-speaker review.
5. **Live Production Deployment:** `v1.3-dev` has **not** been merged to `main` or deployed to Vercel/Render yet.

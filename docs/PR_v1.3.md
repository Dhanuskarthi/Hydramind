# Draft PR: HydraMind v1.3 (`v1.3-dev` → `main`)

> **Status:** Draft — **do not merge or deploy** until the manual checklist below is verified.

## Summary
- **Real-label pipeline & audit:** Added `ml_models/labels/` schema, `validate_labels.py`, `audit_labels.py` (with offline HTML fixture tests), and ingested `events_real.csv` (`56` rows: `6` `verified=yes`, `50` `partial`).
- **Calibrated uncertainty & thresholds:** Added `ml_models/calibrate_uncertainty.py` (`backend/models/conformal.json`, `q_hat = 0.29634`, `n_calibration = 1,009` synthetic, `empirical_coverage = 0.8969`) and `ml_models/tune_thresholds.py` (`tuned=false`, `n_positives=2 < 20` -> keeps fixed defaults).
- **Offline U-Net, hazard separation & transfer scaffolding:** Added `ml_models/unet/`, `hazard` field, and `transfer_experiment.py` (`insufficient_target_labels` at `2 < 5`).
- **Operations & safety:** Added `REQUIRE_TWO_PERSON_APPROVAL`, CSV alert audit export, EN/TA dry-run alert preview, `X-API-Key`-protected `GET /api/v1/feedback/export`, PII email/phone rejection on `POST /api/v1/feedback`, `n >= 30` guard in `scripts/drift_report.py`, `feedback_storage` in `/health`, `scripts/migrate_sqlite_to_postgres.py --dry-run`, and CI flag-parity check (`scripts/check_feature_flags.py`).
- **UI additions:** Added lazy-loaded `FeedbackModal` (`3.32 kB`) and `EN / தமிழ்` static UI toggle (`0` `axe-core` violations, `390px` mobile width).

## Feature Flags & Defaults (`backend/app/config.py`)

| Flag / Env Var | Default | Behaviour |
|---|---|---|
| `ENABLE_ALERT_DISPATCH` | `false` | External SMS/WhatsApp dispatch disabled |
| `REQUIRE_TWO_PERSON_APPROVAL` | `false` | Enforces `drafter != approver` when enabled |
| `STACKING_ENABLED` | `false` | Experimental stacking off; production stays `0.00 LSTM / 1.00 XGBoost` |
| `UNET_ENABLED` | `false` | Disabled until Sen1Floods11/Sentinel-1 weights are trained |
| `UNCERTAINTY_ENABLED` | `false` | Conformal `probability_interval` hidden until enabled |
| `ENABLE_BACKGROUND_REFRESH` | `true` | Background weather/grid cache refresh |
| `DATABASE_URL` | `""` (unset) | SQLite default (`storage_mode: "ephemeral"`, `feedback_storage: "ephemeral"`) |

## What Is Validated vs Not Validated on Real Data
- **Validated (`n = 56` rows in `ml_models/labels/events_real.csv`):** Schema/bbox/date validation passes; `6` `verified=yes` events (`Nilgiris=2`, `Wayanad=2`, `Chennai=2`) and `50` `partial` GSI Bhukosh rows.
- **Not statistically validated on real data:** Each split (`train/val/test`) and district (`Nilgiris`/`Wayanad`) has `< 5` verified positives (`0` in 2024–2025 test split), and total verified positives `< 20`. Therefore:
  - Headline real F1/ROC-AUC stays `"insufficient positives"`,
  - Production weights stay `0.00 LSTM / 1.00 XGBoost` (synthetic-validation),
  - Risk thresholds stay `"default (not tuned)"`,
  - `docs/TRANSFER_REPORT.md` stays `"insufficient_target_labels"`,
  - `conformal.json` is calibrated on synthetic labels (`"uncertainty estimate (synthetic calibration)"`).

## Rollback Plan
- `v1.2-submission` tag on `main` (`a2d5c80`) is untouched. If any regression appears after merging, revert `main` to tag `v1.2-submission`:
  ```bash
  git checkout main && git reset --hard v1.2-submission && git push --force-with-lease origin main
  ```

## Manual Checklist Before Merging
- [ ] GitHub Actions (`backend` Python 3.11 & 3.12, `frontend` Node 20, `flutter` 3.29.0) are all green on `v1.3-dev`.
- [ ] Vercel preview tested on a phone (light/dark toggle, `EN / தமிழ்`, `FeedbackModal`, no blank map on cold start).
- [ ] Render `/health` (`storage_mode`, `feedback_storage`, `thresholds_status`) and `/api/v1/model-status` verified.
- [ ] `GET /api/v1/feedback/export` tested with `X-API-Key` header (returns `401` without key, CSV with key).

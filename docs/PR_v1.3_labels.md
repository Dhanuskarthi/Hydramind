# Draft PR: HydraMind v1.3 Release (`v1.3-labels` → `main`)

> **Status:** Draft — **do not merge or deploy** until the manual checklist below is verified.

## Summary
- Added the human-in-the-loop label verification workbench (`ml_models/labels/verification_queue.csv`, `scripts/verify_labels_assist.py`, `scripts/apply_reviewed_labels.py`, `docs/LABEL_REVIEW_GUIDE.md`) with offline HTML/PDF fixture tests (`64 passed, 1 skipped` backend; `11 passed` frontend).
- Re-ran `evaluate_and_train.py`, `tune_thresholds.py`, and `transfer_experiment.py`, and added **Section 6. Recommendation** to `docs/metrics.md`.
- Updated `docs/FINAL_VERIFICATION_v1.3.md`, `docs/LIVE_CHECK.md`, `docs/SUBMISSION_CHECKLIST.md`, and `docs/viva_qa.md` (`v1.2` vs `v1.3`, honest real-event answer).

## Verified Events Before vs After
- **Before (Round 9):** `2` verified (`yes`) in-district Nilgiris rows in `ml_models/data/events_real.csv`.
- **Current (`ml_models/labels/events_real.csv`):** `56` validated non-example rows — `6` `verified=yes` (`Nilgiris=2`, `Wayanad=2`, `Chennai=2`) and `50` `partial` GSI Bhukosh rows queued in `verification_queue.csv` for human review (`0` promoted yet).

## What Changed in Metrics
- Synthetic `GroupKFold` (`ROC-AUC = 0.846`, `F1 = 0.590`) and synthetic Temporal (`F1 = 0.842`, `ROC-AUC = 0.945`) remain unchanged.
- Real test split still has `0` positives (`< 5` guard -> `"insufficient positives"`), `risk_thresholds.json` remains `tuned: false` (`n_positives = 2 < 20`), `TRANSFER_REPORT.md` remains `insufficient_target_labels` (`2 < 5`), and production weights remain `0.00 LSTM / 1.00 XGBoost`.

## Rollback Plan
```bash
git checkout main && git reset --hard v1.2-submission && git push --force-with-lease origin main
```

## Manual Checklist Before Merging
- [ ] GitHub Actions (`backend` 3.11 & 3.12, `frontend` Node 20, `flutter` 3.29.0) green on `v1.3-labels`.
- [ ] Vercel (`https://hydramind-enkn.vercel.app/`) verified on a phone (`SAMPLE DATA` -> `LIVE`, `EN / தமிழ்`, `FeedbackModal`, `0` console errors).
- [ ] Render (`https://hydramind.onrender.com/health` and `/api/v1/model-status`) verified in a browser (`storage_mode: "ephemeral"`, `feedback_storage: "ephemeral"`, `xgboost` & `lstm` loaded).
- [ ] `GET /api/v1/feedback/export` tested with `X-API-Key` (`401` without key, CSV with key).

## Post-Merge Tag Command (Run Manually After Merge)
```bash
git tag -a v1.3 -m "HydraMind v1.3: real-label workbench, conformal intervals, feedback & i18n"
```
*(Do not push tags until you confirm the merge.)*

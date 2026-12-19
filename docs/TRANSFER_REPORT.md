# Cross-District Transfer Experiment (Nilgiris → Wayanad)

- **Generated:** `2026-12-19T17:25:44.779645+00:00`
- **Source District (Nilgiris) verified positives (`ml_models/labels/`):** `0`
- **Target District (Wayanad) verified positives (`ml_models/labels/`):** `0`
- **Status:** `insufficient_target_labels` — no labels for the target district (Wayanad) yet (verified target positives = 0; minimum 5 required).

## Planned Protocol
1. Train XGBoost on verified `Nilgiris` labels (`is_example=false`, `verified=yes`).
2. Evaluate zero-shot on held-out `Wayanad` labels with 1000x bootstrap 95% CIs (`F1`, `ROC-AUC`, `PR-AUC`, `Brier`).

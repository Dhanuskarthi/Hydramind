# Cross-District Transfer Experiment (Nilgiris → Wayanad)

- **Generated:** `2026-12-20T06:43:09.710279+00:00`
- **Source District (Nilgiris) verified positives (`ml_models/labels/`):** `2`
- **Target District (Wayanad) verified positives (`ml_models/labels/`):** `2`
- **Status:** `insufficient_target_labels` — insufficient target positives (2 < 5) for statistical transfer evaluation.

## Planned Protocol
1. Train XGBoost on verified `Nilgiris` labels (`is_example=false`, `verified=yes`).
2. Evaluate zero-shot on held-out `Wayanad` labels with 1000x bootstrap 95% CIs (`F1`, `ROC-AUC`, `PR-AUC`, `Brier`).

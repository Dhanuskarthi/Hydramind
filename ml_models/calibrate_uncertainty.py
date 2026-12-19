#!/usr/bin/env python3
"""Calibrate split-conformal prediction intervals on held-out synthetic validation predictions."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.ai.features import FEATURE_COLUMNS  # noqa: E402
from app.ai.uncertainty import compute_conformal_quantile  # noqa: E402
from app.ai.xgboost_predictor import XGBoostPredictor  # noqa: E402

DATA_CSV = REPO_ROOT / "ml_models" / "xgb_training_data.csv"
OUT_JSON = REPO_ROOT / "backend" / "models" / "conformal.json"


def calibrate_and_save(
    data_csv: Path = DATA_CSV,
    out_path: Path = OUT_JSON,
    seed: int = 42,
) -> dict:
    df = pd.read_csv(data_csv)
    X = df[FEATURE_COLUMNS].astype(float)
    y = df["flooded"].astype(int).values

    predictor = XGBoostPredictor(
        model_path=str(REPO_ROOT / "backend" / "models" / "flood_susceptibility.json"),
        calibrator_path=str(REPO_ROOT / "backend" / "models" / "xgb_calibrator.json"),
    )
    probs = np.asarray(predictor.predict_proba(X, calibrated=True), dtype=float).ravel()

    rng = np.random.default_rng(seed)
    idx = rng.permutation(len(y))
    half = len(idx) // 2
    cal_idx, test_idx = idx[:half], idx[half:]

    cal_p, cal_y = probs[cal_idx], y[cal_idx]
    test_p, test_y = probs[test_idx], y[test_idx]

    alphas_summary: dict[str, dict] = {}
    for alpha in (0.10, 0.20):
        q_hat = compute_conformal_quantile(cal_p, cal_y, alpha=alpha)
        covered = np.abs(test_y - test_p) <= q_hat
        alphas_summary[f"{alpha:.2f}"] = {
            "q_hat": round(float(q_hat), 6),
            "empirical_coverage": round(float(np.mean(covered)), 4),
        }

    primary = alphas_summary["0.10"]
    payload = {
        "q_hat": primary["q_hat"],
        "alpha": 0.10,
        "n_calibration": int(len(cal_idx)),
        "n_heldout_eval": int(len(test_idx)),
        "empirical_coverage": primary["empirical_coverage"],
        "alphas": alphas_summary,
        "label_provenance": "synthetic labels",
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


if __name__ == "__main__":
    res = calibrate_and_save()
    print(json.dumps(res, indent=2))

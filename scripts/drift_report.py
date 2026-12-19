#!/usr/bin/env python3
"""Compute PSI and KS drift between recent prediction history and training data, writing docs/DRIFT_REPORT.md."""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))
from app.services.sqlite_store import get_prediction_history  # noqa: E402


def compute_psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    exp = np.asarray(expected, dtype=float)
    act = np.asarray(actual, dtype=float)
    if len(exp) < 2 or len(act) < 2:
        return 0.0
    quantiles = np.linspace(0.0, 1.0, bins + 1)
    edges = np.unique(np.quantile(exp, quantiles))
    if len(edges) < 2:
        return 0.0
    edges[0], edges[-1] = -np.inf, np.inf
    exp_pct = np.clip(np.histogram(exp, bins=edges)[0] / len(exp), 1e-4, 1.0)
    act_pct = np.clip(np.histogram(act, bins=edges)[0] / len(act), 1e-4, 1.0)
    return float(np.sum((act_pct - exp_pct) * np.log(act_pct / exp_pct)))


def generate_drift_report(
    train_csv: Path = REPO_ROOT / "ml_models" / "xgb_training_data.csv",
    out_path: Path = REPO_ROOT / "docs" / "DRIFT_REPORT.md",
) -> dict:
    train_df = pd.read_csv(train_csv)
    hist = get_prediction_history(limit=200)
    rain_train = train_df["rainfall_current_rainfall_mm"].dropna().values

    if len(hist) < 5:
        status = "insufficient_live_samples"
        psi_val, ks_stat, ks_p = 0.0, 0.0, 1.0
        note = f"Only {len(hist)} recent prediction rows in SQLite (< 5 needed for drift test)."
    else:
        hist_rain = np.array([float(r.get("rainfall_mm") or 0.0) for r in hist], dtype=float)
        psi_val = compute_psi(rain_train, hist_rain)
        ks_res = ks_2samp(rain_train, hist_rain)
        ks_stat, ks_p = float(ks_res.statistic), float(ks_res.pvalue)
        status = "ok"
        note = f"Compared {len(hist)} recent rows against {len(rain_train)} training rows."

    interp = "PSI < 0.10 (stable)" if psi_val < 0.10 else "Monitor (> 0.10)"
    lines = [
        "# HydraMind Feature & Prediction Drift Report",
        "",
        f"- **Generated:** `{datetime.now(timezone.utc).isoformat()}`",
        f"- **Status:** `{status}` — {note}",
        "",
        "| Feature / Signal | PSI | KS Statistic | KS p-value | Interpretation |",
        "|---|---:|---:|---:|---|",
        f"| `rainfall_current_rainfall_mm` | {psi_val:.4f} | {ks_stat:.4f} | {ks_p:.4f} | {interp} |",
        "",
    ]
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return {"status": status, "n_recent": len(hist), "psi": psi_val, "ks_stat": ks_stat}


if __name__ == "__main__":
    print(generate_drift_report())

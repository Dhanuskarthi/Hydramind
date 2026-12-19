"""Split-conformal prediction interval helper for flood/landslide probabilities."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from app.config import settings

MIN_CONFORMAL_CALIBRATION = 50


def compute_conformal_quantile(val_probs: np.ndarray, val_y: np.ndarray, alpha: float = 0.10) -> float:
    """Compute split-conformal nonconformity quantile |y - p| at level 1 - alpha."""
    p = np.asarray(val_probs, dtype=float)
    y = np.asarray(val_y, dtype=float)
    if len(p) == 0:
        return 0.25
    scores = np.abs(y - p)
    n = len(scores)
    q_level = min(1.0, max(0.0, np.ceil((n + 1) * (1.0 - alpha)) / n))
    return float(np.quantile(scores, q_level, method="higher" if hasattr(np, "quantile") else "linear"))


def load_conformal_calibration(model_dir: str | Path | None = None) -> dict:
    """Load conformal.json; return not-calibrated status if missing or n_calibration < 50."""
    base_dir = Path(model_dir) if model_dir is not None else Path(settings.MODEL_DIR)
    path = base_dir / "conformal.json"
    if not path.exists():
        return {"q_hat": None, "status": "not calibrated", "interval_provenance": None, "n_calibration": 0}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        n_cal = int(data.get("n_calibration", 0))
        q_hat = data.get("q_hat")
        if n_cal < MIN_CONFORMAL_CALIBRATION or q_hat is None:
            return {"q_hat": None, "status": "not calibrated", "interval_provenance": None, "n_calibration": n_cal}
        return {
            "q_hat": float(q_hat),
            "alpha": float(data.get("alpha", 0.10)),
            "n_calibration": n_cal,
            "status": "calibrated",
            "interval_provenance": str(data.get("label_provenance", "synthetic labels")),
        }
    except Exception:
        return {"q_hat": None, "status": "not calibrated", "interval_provenance": None, "n_calibration": 0}


def predict_interval(prob: float, q_hat: float) -> list[float]:
    """Return clipped [low, high] probability interval."""
    p = float(np.clip(prob, 0.0, 1.0))
    return [round(max(0.0, p - q_hat), 4), round(min(1.0, p + q_hat), 4)]


def get_probability_interval_details(
    prob: float,
    enabled: bool | None = None,
    model_dir: str | Path | None = None,
) -> dict:
    """Return probability_interval plus calibration status and provenance (no hidden defaults)."""
    is_enabled = settings.UNCERTAINTY_ENABLED if enabled is None else enabled
    if not is_enabled:
        return {
            "probability_interval": None,
            "probability_interval_status": "disabled",
            "interval_provenance": None,
        }
    cal = load_conformal_calibration(model_dir=model_dir)
    if cal["q_hat"] is None:
        return {
            "probability_interval": None,
            "probability_interval_status": "not calibrated",
            "interval_provenance": None,
        }
    return {
        "probability_interval": predict_interval(prob, q_hat=cal["q_hat"]),
        "probability_interval_status": "calibrated",
        "interval_provenance": cal["interval_provenance"],
    }


def get_probability_interval(
    prob: float,
    enabled: bool | None = None,
    q_hat: float | None = None,
    model_dir: str | Path | None = None,
) -> list[float] | None:
    is_enabled = settings.UNCERTAINTY_ENABLED if enabled is None else enabled
    if not is_enabled:
        return None
    if q_hat is not None:
        return predict_interval(prob, q_hat=q_hat)
    return get_probability_interval_details(prob, enabled=True, model_dir=model_dir)["probability_interval"]

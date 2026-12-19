"""Split-conformal prediction interval helper for flood/landslide probabilities."""
from __future__ import annotations

import numpy as np

from app.config import settings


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


def predict_interval(prob: float, q_hat: float = 0.20) -> list[float]:
    """Return clipped [low, high] probability interval."""
    p = float(np.clip(prob, 0.0, 1.0))
    return [round(max(0.0, p - q_hat), 4), round(min(1.0, p + q_hat), 4)]


def get_probability_interval(prob: float, enabled: bool | None = None, q_hat: float = 0.20) -> list[float] | None:
    is_enabled = settings.UNCERTAINTY_ENABLED if enabled is None else enabled
    if not is_enabled:
        return None
    return predict_interval(prob, q_hat=q_hat)

"""Lightweight runtime wrapper for exported Sentinel-1 flood U-Net weights (disabled by default)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from app.config import settings


def get_unet_status(model_dir: str | None = None, enabled: bool | None = None) -> str:
    is_enabled = settings.UNET_ENABLED if enabled is None else enabled
    base = Path(model_dir or settings.MODEL_DIR)
    has_weights = (base / "unet_flood.onnx").exists() or (base / "unet_flood.npz").exists()
    if not is_enabled or not has_weights:
        return "disabled (no weights)"
    return "loaded"


def predict_flood_mask(
    sar_tensor: np.ndarray,
    model_dir: str | None = None,
    enabled: bool | None = None,
) -> dict[str, Any]:
    """
    Run CPU U-Net mask inference on shape (2, H, W) [VV, VH] when UNET_ENABLED=true and weights exist.
    Returns status='disabled (no weights)' otherwise.
    """
    if sar_tensor.ndim != 3 or sar_tensor.shape[0] != 2:
        raise ValueError(f"Expected SAR tensor shape (2, H, W), got {sar_tensor.shape}")

    status = get_unet_status(model_dir=model_dir, enabled=enabled)
    if status != "loaded":
        return {"status": status, "flooded_fraction": None, "mask_preview": None}

    base = Path(model_dir or settings.MODEL_DIR)
    npz_path = base / "unet_flood.npz"
    if npz_path.exists():
        weights = np.load(npz_path)
        w = weights["w"]  # shape (2,)
        b = float(weights["b"])
        logits = np.tensordot(w, sar_tensor, axes=([0], [0])) + b
        probs = 1.0 / (1.0 + np.exp(-np.clip(logits, -20.0, 20.0)))
        mask = (probs >= 0.5).astype(np.uint8)
        return {
            "status": "loaded",
            "flooded_fraction": float(mask.mean()),
            "mask_preview": mask[:: max(1, mask.shape[0] // 8), :: max(1, mask.shape[1] // 8)].tolist(),
        }
    return {"status": "disabled (no weights)", "flooded_fraction": None, "mask_preview": None}

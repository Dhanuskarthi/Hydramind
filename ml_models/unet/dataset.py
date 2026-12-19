"""Dataset loader & Dice+BCE loss helpers for Sentinel-1 SAR flood tiles (offline training)."""
from __future__ import annotations

from pathlib import Path

import numpy as np


def compute_segmentation_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """Compute IoU, Dice, precision, and recall on binary masks (ignoring nodata < 0)."""
    valid = y_true >= 0
    yt = (y_true[valid] > 0.5).astype(np.int64)
    yp = (y_pred[valid] > 0.5).astype(np.int64)
    tp = int(((yt == 1) & (yp == 1)).sum())
    fp = int(((yt == 0) & (yp == 1)).sum())
    fn = int(((yt == 1) & (yp == 0)).sum())
    iou = tp / max(tp + fp + fn, 1)
    dice = (2 * tp) / max(2 * tp + fp + fn, 1)
    prec = tp / max(tp + fp, 1)
    rec = tp / max(tp + fn, 1)
    return {"iou": float(iou), "dice": float(dice), "precision": float(prec), "recall": float(rec)}


def discover_tile_pairs(data_dir: Path) -> list[tuple[Path, Path]]:
    """Find matching (image, mask) pairs under data_dir/images and data_dir/masks."""
    img_dir = data_dir / "images"
    msk_dir = data_dir / "masks"
    if not img_dir.exists() or not msk_dir.exists():
        return []
    pairs = []
    for img_path in sorted(img_dir.iterdir()):
        if img_path.suffix.lower() not in {".npy", ".tif", ".tiff"}:
            continue
        cand = msk_dir / img_path.name
        if cand.exists():
            pairs.append((img_path, cand))
    return pairs

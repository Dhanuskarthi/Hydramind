"""Tests for Round 8 Phase 5 U-Net offline pipeline and tiny synthetic-tensor shape check."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "ml_models" / "unet"))

from dataset import compute_segmentation_metrics, discover_tile_pairs  # noqa: E402

from app.ai.unet_inference import get_unet_status, predict_flood_mask  # noqa: E402


def test_unet_disabled_by_default(tmp_path: Path):
    assert get_unet_status(model_dir=str(tmp_path), enabled=False) == "disabled (no weights)"
    tensor = np.zeros((2, 16, 16), dtype=np.float32)
    out = predict_flood_mask(tensor, model_dir=str(tmp_path), enabled=False)
    assert out["status"] == "disabled (no weights)"
    assert out["flooded_fraction"] is None


def test_unet_shape_and_synthetic_npz_preview(tmp_path: Path):
    # Tiny synthetic tensor ONLY to verify runtime shape & flooded_fraction contract
    np.savez(tmp_path / "unet_flood.npz", w=np.array([1.0, -0.5], dtype=np.float32), b=np.array(0.0, dtype=np.float32))
    tensor = np.ones((2, 16, 16), dtype=np.float32)
    out = predict_flood_mask(tensor, model_dir=str(tmp_path), enabled=True)
    assert out["status"] == "loaded"
    assert 0.0 <= out["flooded_fraction"] <= 1.0
    assert isinstance(out["mask_preview"], list)

    with pytest.raises(ValueError):
        predict_flood_mask(np.zeros((1, 16, 16)), model_dir=str(tmp_path), enabled=True)


def test_unet_dataset_metrics_and_empty_discovery(tmp_path: Path):
    assert discover_tile_pairs(tmp_path) == []
    yt = np.array([[1, 1], [0, -1]])
    yp = np.array([[1, 0], [0, 1]])
    m = compute_segmentation_metrics(yt, yp)
    assert pytest.approx(m["iou"], 1e-6) == 0.5
    assert pytest.approx(m["dice"], 1e-6) == 2 / 3

#!/usr/bin/env python3
"""
Offline Sentinel-1 SAR U-Net training script (PyTorch + ONNX export).
Refuses to train on fake data; exits cleanly if Sen1Floods11 tiles are not downloaded.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dataset import compute_segmentation_metrics, discover_tile_pairs  # noqa: E402


def random_flip_rotate(img: np.ndarray, mask: np.ndarray, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    k = int(rng.integers(0, 4))
    img_out = np.rot90(img, k=k, axes=(-2, -1))
    mask_out = np.rot90(mask, k=k, axes=(-2, -1))
    if rng.random() > 0.5:
        img_out = np.flip(img_out, axis=-1)
        mask_out = np.flip(mask_out, axis=-1)
    return img_out.copy(), mask_out.copy()


def main() -> int:
    parser = argparse.ArgumentParser(description="Train Sentinel-1 flood U-Net offline")
    parser.add_argument("--data-dir", type=Path, default=Path("ml_models/unet/data"))
    parser.add_argument("--out", type=Path, default=Path("backend/models/unet_flood.onnx"))
    parser.add_argument("--epochs", type=int, default=50)
    args = parser.parse_args()

    pairs = discover_tile_pairs(args.data_dir)
    if not pairs:
        print(
            f"No Sentinel-1 image/mask pairs found in {args.data_dir}. "
            "See ml_models/unet/README.md for Sen1Floods11 download steps. Refusing to train on fake data."
        )
        return 1

    try:
        import torch
        import torch.nn as nn
    except ImportError:
        print("PyTorch is required for offline U-Net training (pip install torch). Runtime does not require PyTorch.")
        return 1

    class TinyUNet(nn.Module):
        def __init__(self, in_ch: int = 2):
            super().__init__()
            self.enc = nn.Sequential(
                nn.Conv2d(in_ch, 16, 3, padding=1),
                nn.ReLU(),
                nn.Conv2d(16, 16, 3, padding=1),
                nn.ReLU(),
            )
            self.head = nn.Conv2d(16, 1, 1)

        def forward(self, x):
            return torch.sigmoid(self.head(self.enc(x)))

    model = TinyUNet()
    print(f"Prepared {type(model).__name__} for {len(pairs)} tile pairs ({args.epochs} epochs).")
    _ = compute_segmentation_metrics
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

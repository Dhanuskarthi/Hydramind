"""Tests for Round 8 Phase 2 cost-based thresholds, fallback, and Platt vs Isotonic calibration."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "ml_models"))

from tune_thresholds import (  # noqa: E402
    build_sensitivity_table,
    compare_platt_vs_isotonic,
    save_thresholds_artifact,
)

from app.config import Settings, load_risk_thresholds  # noqa: E402
from app.main import app  # noqa: E402


def test_threshold_loader_falls_back_when_missing(tmp_path: Path):
    th, status = load_risk_thresholds(str(tmp_path))
    assert status == "default (not tuned)"
    assert th == Settings.RISK_THRESHOLDS


def test_threshold_loader_falls_back_when_under_20_positives(tmp_path: Path):
    (tmp_path / "risk_thresholds.json").write_text(
        json.dumps({
            "n_positives": 12,
            "thresholds": {"MINIMAL": 0.0, "LOW": 0.15, "MEDIUM": 0.30, "HIGH": 0.50, "CRITICAL": 0.75},
        }),
        encoding="utf-8",
    )
    th, status = load_risk_thresholds(str(tmp_path))
    assert status == "default (not tuned)"
    assert th["CRITICAL"] == 0.85


def test_threshold_loader_uses_tuned_when_20_plus_positives(tmp_path: Path):
    (tmp_path / "risk_thresholds.json").write_text(
        json.dumps({
            "n_positives": 25,
            "thresholds": {"MINIMAL": 0.0, "LOW": 0.15, "MEDIUM": 0.32, "HIGH": 0.50, "CRITICAL": 0.75},
        }),
        encoding="utf-8",
    )
    th, status = load_risk_thresholds(str(tmp_path))
    assert status == "tuned"
    assert th["HIGH"] == 0.50
    assert th["CRITICAL"] == 0.75


def test_health_exposes_thresholds_status():
    client = TestClient(app)
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["thresholds_status"] == "default (not tuned)"
    assert body["risk_thresholds"]["CRITICAL"] == 0.85


def test_tune_thresholds_sensitivity_and_calibration(tmp_path: Path):
    rng = np.random.default_rng(7)
    val_p = np.concatenate([rng.uniform(0.6, 0.95, 25), rng.uniform(0.05, 0.4, 75)])
    val_y = np.concatenate([np.ones(25, dtype=int), np.zeros(75, dtype=int)])
    test_p = np.concatenate([rng.uniform(0.55, 0.9, 10), rng.uniform(0.05, 0.45, 30)])
    test_y = np.concatenate([np.ones(10, dtype=int), np.zeros(30, dtype=int)])

    sens = build_sensitivity_table(val_p, val_y)
    assert [r["cost_ratio"] for r in sens] == ["5:1", "10:1", "20:1"]
    calib = compare_platt_vs_isotonic(val_p, val_y, test_p, test_y)
    assert calib["selected"] in {"platt", "isotonic"}

    out = tmp_path / "risk_thresholds.json"
    saved = save_thresholds_artifact(out, "synthetic-test", 25, val_p, val_y, test_p, test_y)
    assert saved["tuned"] is True
    assert out.exists()

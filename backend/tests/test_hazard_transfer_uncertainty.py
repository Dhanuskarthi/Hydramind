"""Tests for Round 8 Phase 6 hazard separation, transfer report, and conformal uncertainty."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "ml_models"))

from transfer_experiment import run_transfer_report  # noqa: E402

from app.ai.uncertainty import compute_conformal_quantile, get_probability_interval  # noqa: E402
from app.main import app  # noqa: E402


def test_uncertainty_disabled_by_default_and_interval_bounds():
    assert get_probability_interval(0.65) is None
    q = compute_conformal_quantile(np.array([0.8, 0.2, 0.7, 0.1]), np.array([1, 0, 1, 0]), alpha=0.10)
    assert 0.0 <= q <= 1.0
    iv = get_probability_interval(0.65, enabled=True, q_hat=q)
    assert iv is not None and len(iv) == 2 and 0.0 <= iv[0] <= 0.65 <= iv[1] <= 1.0


def test_predict_custom_returns_hazard_and_optional_interval():
    client = TestClient(app)
    res = client.post("/api/v1/predict/custom", json={"rainfall_mm": 140.0, "soil_moisture_pct": 80.0})
    assert res.status_code == 200
    body = res.json()
    assert body["hazard"] == "combined"
    assert body["probability_interval"] is None


def test_transfer_report_handles_zero_target_labels(tmp_path: Path):
    out = tmp_path / "TRANSFER_REPORT.md"
    res = run_transfer_report(out_path=out)
    assert res["status"] == "insufficient_target_labels"
    assert "no labels for the target district" in out.read_text(encoding="utf-8")

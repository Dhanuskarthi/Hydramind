"""Tests for Round 8 Phase 6 hazard separation, transfer report, and conformal uncertainty."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "ml_models"))

from transfer_experiment import run_transfer_report  # noqa: E402

from app.ai.uncertainty import (  # noqa: E402
    compute_conformal_quantile,
    get_probability_interval,
    get_probability_interval_details,
)
from app.main import app  # noqa: E402


def test_uncertainty_disabled_by_default_and_interval_bounds(tmp_path: Path):
    import json

    assert get_probability_interval(0.65) is None
    q = compute_conformal_quantile(np.array([0.8, 0.2, 0.7, 0.1]), np.array([1, 0, 1, 0]), alpha=0.10)
    assert 0.0 <= q <= 1.0
    iv = get_probability_interval(0.65, enabled=True, q_hat=q)
    assert iv is not None and len(iv) == 2 and 0.0 <= iv[0] <= 0.65 <= iv[1] <= 1.0

    # Missing conformal.json -> null + "not calibrated"
    missing_res = get_probability_interval_details(0.5, enabled=True, model_dir=tmp_path)
    assert missing_res["probability_interval"] is None
    assert missing_res["probability_interval_status"] == "not calibrated"

    # Small n_calibration < 50 -> null + "not calibrated"
    (tmp_path / "conformal.json").write_text(
        json.dumps({"q_hat": 0.15, "n_calibration": 12, "label_provenance": "synthetic labels"}),
        encoding="utf-8",
    )
    small_res = get_probability_interval_details(0.5, enabled=True, model_dir=tmp_path)
    assert small_res["probability_interval"] is None
    assert small_res["probability_interval_status"] == "not calibrated"

    # Valid conformal.json -> clipped [0, 1] + provenance
    (tmp_path / "conformal.json").write_text(
        json.dumps({"q_hat": 0.30, "n_calibration": 120, "label_provenance": "synthetic labels"}),
        encoding="utf-8",
    )
    valid_res = get_probability_interval_details(0.90, enabled=True, model_dir=tmp_path)
    assert valid_res["probability_interval"] == [0.6, 1.0]
    assert valid_res["probability_interval_status"] == "calibrated"
    assert valid_res["interval_provenance"] == "synthetic labels"


def test_predict_custom_returns_hazard_and_optional_interval():
    client = TestClient(app)
    res = client.post("/api/v1/predict/custom", json={"rainfall_mm": 140.0, "soil_moisture_pct": 80.0})
    assert res.status_code == 200
    body = res.json()
    assert body["hazard"] == "combined"
    assert body["probability_interval"] is None


def test_transfer_report_handles_zero_target_labels(tmp_path: Path):
    empty_labels = tmp_path / "empty_labels"
    empty_labels.mkdir()
    out = tmp_path / "TRANSFER_REPORT.md"
    res = run_transfer_report(labels_dir=empty_labels, out_path=out)
    assert res["status"] == "insufficient_target_labels"
    assert "no labels for the target district" in out.read_text(encoding="utf-8")

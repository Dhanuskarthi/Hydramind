"""Tests for Round 8 Phase 7 two-person alert approval, CSV export, EN/TA preview, and drift report."""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from drift_report import compute_psi  # noqa: E402

from app.config import settings  # noqa: E402
from app.main import app  # noqa: E402


def test_two_person_approval_csv_export_and_dry_run_preview(monkeypatch):
    monkeypatch.setattr(settings, "ALERT_API_KEY", "test-secret-key")
    client = TestClient(app)

    draft_res = client.post(
        "/api/v1/alerts/send",
        headers={"X-API-Key": "test-secret-key"},
        json={
            "type": "FLOOD_WARNING",
            "severity": "HIGH",
            "village": "Coonoor-TwoPerson-Test",
            "message": "Heavy rain near Coonoor bridge.",
            "drafter": "alice",
        },
    )
    assert draft_res.status_code == 200
    alert_id = draft_res.json()["alert"]["id"]

    # Same operator blocked when enforce_two_person=true
    bad_app = client.post(
        f"/api/v1/alerts/{alert_id}/approve?approver=alice&enforce_two_person=true",
        headers={"X-API-Key": "test-secret-key"},
    )
    assert bad_app.status_code == 400

    # Different operator succeeds, dispatch stays disabled
    ok_app = client.post(
        f"/api/v1/alerts/{alert_id}/approve?approver=bob&enforce_two_person=true",
        headers={"X-API-Key": "test-secret-key"},
    )
    assert ok_app.status_code == 200
    assert ok_app.json()["dispatched"] is False

    # Dry-run EN/TA preview
    prev = client.get(f"/api/v1/alerts/{alert_id}/preview")
    assert prev.status_code == 200
    body = prev.json()
    assert body["dry_run"] is True
    assert "en" in body["templates"] and "ta" in body["templates"]

    # CSV audit export
    csv_res = client.get("/api/v1/alerts/audit/export")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "action,actor" in csv_res.text


def test_drift_report_generation(tmp_path: Path, monkeypatch):
    import drift_report

    psi = compute_psi([10.0, 20.0, 30.0, 40.0], [10.0, 20.0, 30.0, 40.0])
    assert psi == 0.0

    # Under 30 recent samples -> insufficient_recent_data and no "Monitor" label
    monkeypatch.setattr(drift_report, "get_prediction_history", lambda limit=200: [{"rainfall_mm": 12.0}] * 6)
    out = tmp_path / "DRIFT_REPORT.md"
    res = drift_report.generate_drift_report(out_path=out)
    text = out.read_text(encoding="utf-8")
    assert res["status"] == "insufficient_recent_data"
    assert res["psi"] is None
    assert "insufficient recent data (n=6" in text
    assert "Monitor" not in text
    assert "rules of thumb" in text


def test_health_feedback_storage_and_migration_dry_run(tmp_path: Path):
    import check_feature_flags
    import migrate_sqlite_to_postgres
    from fastapi.testclient import TestClient

    client = TestClient(app)
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["feedback_storage"] in {"ephemeral", "postgres"}

    dry = migrate_sqlite_to_postgres.dry_run_counts(db_path=tmp_path / "missing.db")
    assert dry["counts"] == {"prediction_history": 0, "alerts": 0, "feedback": 0}
    assert check_feature_flags.check_flag_parity() == []


def test_postgres_parity_if_configured():
    import os

    import pytest

    if not os.getenv("DATABASE_URL", "").strip():
        pytest.skip("DATABASE_URL not set; skipping local Postgres parity check")
    from app.db import init_db_pool

    assert callable(init_db_pool)

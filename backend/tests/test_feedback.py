"""Tests for Round 8 Phase 8 & Round 9 Phase 1 anonymous feedback endpoint and CSV export."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app


def test_feedback_submission_pii_guard_and_protected_csv_export(monkeypatch):
    monkeypatch.setattr(settings, "ALERT_API_KEY", "test-secret-key")
    client = TestClient(app)

    # PII-like comments rejected
    bad_email = client.post(
        "/api/v1/feedback",
        json={"rating": 4, "comment": "Reach me at user@example.com", "actually_affected": "no"},
    )
    assert bad_email.status_code == 422
    assert "phone numbers" in bad_email.json()["detail"].lower()

    bad_phone = client.post(
        "/api/v1/feedback",
        json={"rating": 4, "comment": "Call +91 98765 43210", "actually_affected": "no"},
    )
    assert bad_phone.status_code == 422

    # Clean anonymous feedback allowed
    res = client.post(
        "/api/v1/feedback",
        json={
            "rating": 4,
            "comment": "Map loaded cleanly on phone.",
            "actually_affected": "no",
            "district": "Nilgiris",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "saved"
    assert "No personal data" in body["privacy_note"]

    # Export denied without API key, allowed with X-API-Key
    unauth = client.get("/api/v1/feedback/export")
    assert unauth.status_code == 401

    csv_res = client.get("/api/v1/feedback/export", headers={"X-API-Key": "test-secret-key"})
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "rating,comment,actually_affected" in csv_res.text

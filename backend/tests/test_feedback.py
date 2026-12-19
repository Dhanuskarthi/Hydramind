"""Tests for Round 8 Phase 8 anonymous feedback endpoint and CSV export."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_feedback_submission_and_csv_export():
    client = TestClient(app)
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

    csv_res = client.get("/api/v1/feedback/export")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "rating,comment,actually_affected" in csv_res.text

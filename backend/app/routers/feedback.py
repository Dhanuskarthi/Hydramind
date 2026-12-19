"""Anonymous user-study feedback endpoints (no PII stored)."""
from __future__ import annotations

import csv
import io
from typing import Literal

from fastapi import APIRouter, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.services.sqlite_store import list_feedback, save_feedback

router = APIRouter(prefix="/api/v1", tags=["feedback"])


class FeedbackRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    comment: str = Field(default="", max_length=500)
    actually_affected: Literal["yes", "no", "unsure"] = "unsure"
    district: str = Field(default="Nilgiris", max_length=80)


@router.post("/feedback")
async def submit_feedback(payload: FeedbackRequest):
    row_id = save_feedback(
        rating=payload.rating,
        comment=payload.comment,
        actually_affected=payload.actually_affected,
        district=payload.district,
    )
    return {
        "id": row_id,
        "status": "saved",
        "privacy_note": "No personal data or IP addresses are collected or stored.",
    }


@router.get("/feedback/export")
async def export_feedback_csv(limit: int = Query(500, ge=1, le=5000)):
    rows = list_feedback(limit=limit)
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=["id", "rating", "comment", "actually_affected", "district", "created_at"],
        extrasaction="ignore",
    )
    writer.writeheader()
    for r in rows:
        writer.writerow(r)
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="hydramind_feedback.csv"'},
    )

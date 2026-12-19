"""Anonymous user-study feedback endpoints (no PII stored)."""
from __future__ import annotations

import csv
import io
import re
import time
from collections import defaultdict, deque
from typing import Literal, Optional

from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.routers.alerts import _verify_api_key
from app.services.sqlite_store import list_feedback, save_feedback

router = APIRouter(prefix="/api/v1", tags=["feedback"])

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+?\d[\d\s\-().]{7,}\d)")

_RATE_WINDOW_SEC = 60.0
_RATE_MAX_REQUESTS = 10
_REQUEST_TIMESTAMPS: dict[str, deque[float]] = defaultdict(deque)


class FeedbackRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    comment: str = Field(default="", max_length=500)
    actually_affected: Literal["yes", "no", "unsure"] = "unsure"
    district: str = Field(default="Nilgiris", max_length=80)


def _check_rate_limit(client_ip: str) -> None:
    now = time.monotonic()
    q = _REQUEST_TIMESTAMPS[client_ip]
    while q and now - q[0] > _RATE_WINDOW_SEC:
        q.popleft()
    if len(q) >= _RATE_MAX_REQUESTS:
        raise HTTPException(status_code=429, detail="Too many feedback submissions. Please wait a minute.")
    q.append(now)


def contains_pii(text: str) -> bool:
    if not text:
        return False
    return bool(_EMAIL_RE.search(text) or _PHONE_RE.search(text))


@router.post("/feedback")
async def submit_feedback(payload: FeedbackRequest, request: Request):
    client_ip = request.client.host if request.client else "unknown"
    _check_rate_limit(client_ip)
    if contains_pii(payload.comment):
        raise HTTPException(
            status_code=422,
            detail="Please do not include names, phone numbers, or email addresses in feedback comments.",
        )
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
async def export_feedback_csv(
    limit: int = Query(500, ge=1, le=5000),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
):
    _verify_api_key(x_api_key)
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

from collections import defaultdict, deque
from datetime import datetime, timezone
import hmac
import time
from typing import Literal, Optional

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

from app.config import settings
from app.db import persist_alert_draft

router = APIRouter(prefix="/api/v1", tags=["alerts"])

# In-memory alert draft store. External SMS/WhatsApp/siren dispatch is not wired yet
# (dispatch integration planned).
_ALERTS: list[dict] = []

# Simple in-memory sliding-window rate limiter: max 5 drafts per 60s per client IP
_RATE_WINDOW_SEC = 60.0
_RATE_MAX_REQUESTS = 5
_REQUEST_TIMESTAMPS: dict[str, deque[float]] = defaultdict(deque)


class AlertDraftRequest(BaseModel):
    type: Literal["FLOOD_WARNING", "LANDSLIDE_ADVISORY", "EVACUATION_NOTICE", "ALL_CLEAR"] = "FLOOD_WARNING"
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    village: str = Field(..., min_length=2, max_length=120)
    message: str = Field(..., min_length=5, max_length=500)


@router.get("/alerts")
async def get_alerts():
    """Return drafted alerts stored in memory (no external dispatch integration yet)."""
    return _ALERTS


@router.post("/alerts/send")
async def draft_alert(
    alert: AlertDraftRequest,
    request: Request,
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
):
    """
    Alert drafting endpoint (dispatch integration planned).
    Requires X-API-Key matching ALERT_API_KEY and is rate-limited.
    """
    expected_key = settings.ALERT_API_KEY
    if not expected_key:
        raise HTTPException(
            status_code=503,
            detail="Alert drafting disabled: ALERT_API_KEY is not configured on the server.",
        )
    if not x_api_key or not hmac.compare_digest(x_api_key, expected_key):
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key.")

    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    q = _REQUEST_TIMESTAMPS[client_ip]
    while q and (now - q[0]) > _RATE_WINDOW_SEC:
        q.popleft()
    if len(q) >= _RATE_MAX_REQUESTS:
        raise HTTPException(status_code=429, detail="Rate limit exceeded (max 5 alert drafts per minute).")
    q.append(now)

    entry = {
        "id": len(_ALERTS) + 1,
        "type": alert.type,
        "severity": alert.severity,
        "village": alert.village,
        "message": alert.message,
        "status": "drafted",
        "dispatch_note": "alert drafting (dispatch integration planned)",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    _ALERTS.append(entry)
    persisted_db = await persist_alert_draft(entry)
    return {
        "status": "drafted",
        "persisted_to_db": persisted_db,
        "note": "alert drafting (dispatch integration planned)",
        "alert": entry,
    }

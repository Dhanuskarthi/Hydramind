from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import hmac
import time
from typing import Literal, Optional

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, Field

from app.config import settings
from app.db import persist_alert_draft

router = APIRouter(prefix="/api/v1", tags=["alerts"])

# In-memory alert store separating lifecycle states:
#   generated -> draft -> approved -> dispatched (dispatch integration planned)
_ALERTS: list[dict] = []

# Duplicate suppression window (15 minutes for identical village+type+severity)
_DEDUP_WINDOW_SEC = 900.0

# Sliding-window rate limiter: max 5 drafts per 60s per client IP
_RATE_WINDOW_SEC = 60.0
_RATE_MAX_REQUESTS = 5
_REQUEST_TIMESTAMPS: dict[str, deque[float]] = defaultdict(deque)


class AlertDraftRequest(BaseModel):
    type: Literal["FLOOD_WARNING", "LANDSLIDE_ADVISORY", "EVACUATION_NOTICE", "ALL_CLEAR"] = "FLOOD_WARNING"
    severity: Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"] = "MEDIUM"
    village: str = Field(..., min_length=2, max_length=120)
    message: str = Field(..., min_length=5, max_length=500)
    expires_hours: int = Field(default=6, ge=1, le=72)


def _verify_api_key(x_api_key: Optional[str]) -> None:
    expected_key = settings.ALERT_API_KEY
    if not expected_key:
        raise HTTPException(
            status_code=503,
            detail="Alert drafting disabled: ALERT_API_KEY is not configured on the server.",
        )
    if not x_api_key or not hmac.compare_digest(x_api_key, expected_key):
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key.")


@router.get("/alerts")
async def get_alerts():
    """Return non-expired alerts stored in memory (no external dispatch integration yet)."""
    now = datetime.now(timezone.utc)
    active = []
    for a in _ALERTS:
        exp = a.get("expires_at")
        if exp:
            try:
                if datetime.fromisoformat(exp) <= now:
                    continue
            except ValueError:
                pass
        active.append(a)
    return active


@router.post("/alerts/send")
async def draft_alert(
    alert: AlertDraftRequest,
    request: Request,
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
):
    """
    Create a draft notification (does NOT dispatch SMS/sirens; requires approval).
    Requires X-API-Key matching ALERT_API_KEY and is rate-limited.
    """
    _verify_api_key(x_api_key)

    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    q = _REQUEST_TIMESTAMPS[client_ip]
    while q and (now - q[0]) > _RATE_WINDOW_SEC:
        q.popleft()
    if len(q) >= _RATE_MAX_REQUESTS:
        raise HTTPException(status_code=429, detail="Rate limit exceeded (max 5 alert drafts per minute).")
    q.append(now)

    # Duplicate suppression
    now_dt = datetime.now(timezone.utc)
    for existing in reversed(_ALERTS):
        if (
            existing["village"].lower() == alert.village.lower()
            and existing["type"] == alert.type
            and existing["severity"] == alert.severity
        ):
            created = datetime.fromisoformat(existing["timestamp"])
            if (now_dt - created).total_seconds() < _DEDUP_WINDOW_SEC:
                return {
                    "status": existing["status"],
                    "deduplicated": True,
                    "note": "Duplicate alert suppressed within 15-minute window.",
                    "alert": existing,
                }

    entry = {
        "id": len(_ALERTS) + 1,
        "type": alert.type,
        "severity": alert.severity,
        "village": alert.village,
        "message": alert.message,
        "status": "draft",
        "approved_by": None,
        "dispatched": False,
        "dispatch_note": "alert drafting (dispatch integration planned)",
        "timestamp": now_dt.isoformat(),
        "expires_at": (now_dt + timedelta(hours=alert.expires_hours)).isoformat(),
    }
    _ALERTS.append(entry)
    persisted_db = await persist_alert_draft(entry)
    return {
        "status": "draft",
        "deduplicated": False,
        "persisted_to_db": persisted_db,
        "note": "alert drafting (dispatch integration planned)",
        "alert": entry,
    }


@router.post("/alerts/{alert_id}/approve")
async def approve_alert(
    alert_id: int,
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
):
    """Promote a draft alert to 'approved' (still awaits external dispatch integration)."""
    _verify_api_key(x_api_key)
    for entry in _ALERTS:
        if entry["id"] == alert_id:
            entry["status"] = "approved"
            entry["approved_at"] = datetime.now(timezone.utc).isoformat()
            return {
                "status": "approved",
                "dispatched": False,
                "note": "Official draft approved; external SMS/FCM dispatch integration planned.",
                "alert": entry,
            }
    raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found.")

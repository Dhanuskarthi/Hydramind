import csv
import hmac
import io
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.config import settings
from app.db import persist_alert_draft
from app.services.sqlite_store import (
    list_alert_audit_log,
    save_alert,
    update_alert_status,
)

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
    drafter: str = Field(default="api_key_user", min_length=2, max_length=80)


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
        "drafter": alert.drafter,
        "approved_by": None,
        "dispatched": False,
        "dispatch_note": "alert drafting (dispatch integration planned)",
        "timestamp": now_dt.isoformat(),
        "expires_at": (now_dt + timedelta(hours=alert.expires_hours)).isoformat(),
    }
    db_id = save_alert(entry)
    entry["id"] = db_id
    _ALERTS.append(entry)
    persisted_db = await persist_alert_draft(entry)
    return {
        "status": "draft",
        "deduplicated": False,
        "persisted_to_sqlite": True,
        "persisted_to_db": persisted_db,
        "note": "alert drafting (dispatch integration planned; ENABLE_ALERT_DISPATCH=false)",
        "alert": entry,
    }


def dispatch_provider_stub(alert_entry: dict) -> dict:
    """
    Documented SMS/WhatsApp provider interface stub.
    Gated behind settings.ENABLE_ALERT_DISPATCH (OFF by default).
    """
    return {
        "provider": "stub_sms_whatsapp",
        "dispatched": True,
        "village": alert_entry["village"],
        "severity": alert_entry["severity"],
    }


@router.post("/alerts/{alert_id}/approve")
async def approve_alert(
    alert_id: int,
    approver: str = "api_key_user",
    enforce_two_person: Optional[bool] = None,
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
):
    """Promote a draft alert to 'approved'; dispatches only if ENABLE_ALERT_DISPATCH=true."""
    _verify_api_key(x_api_key)
    two_person = settings.REQUIRE_TWO_PERSON_APPROVAL if enforce_two_person is None else enforce_two_person
    for entry in _ALERTS:
        if entry["id"] == alert_id:
            if two_person and entry.get("drafter") == approver:
                raise HTTPException(
                    status_code=400,
                    detail="Two-person approval required: approver must differ from drafter.",
                )
            entry["status"] = "approved"
            entry["approved_by"] = approver
            entry["approved_at"] = datetime.now(timezone.utc).isoformat()
            dispatched = False
            provider = None
            if settings.ENABLE_ALERT_DISPATCH:
                stub_res = dispatch_provider_stub(entry)
                dispatched = bool(stub_res["dispatched"])
                provider = stub_res["provider"]
            entry["dispatched"] = dispatched
            entry["dispatch_provider"] = provider
            update_alert_status(
                alert_id,
                status="approved",
                actor=approver,
                dispatched=dispatched,
                dispatch_provider=provider,
            )
            return {
                "status": "approved",
                "dispatched": dispatched,
                "dispatch_provider": provider,
                "note": (
                    "Approved and passed to dispatch stub."
                    if dispatched
                    else "Official draft approved; dispatch disabled (ENABLE_ALERT_DISPATCH=false)."
                ),
                "alert": entry,
            }
    raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found.")


@router.post("/alerts/{alert_id}/reject")
async def reject_alert(
    alert_id: int,
    reason: str = "operator_rejected",
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
):
    """Reject a drafted alert and record the decision in the SQLite audit log."""
    _verify_api_key(x_api_key)
    for entry in _ALERTS:
        if entry["id"] == alert_id:
            entry["status"] = "rejected"
            entry["rejected_by"] = "api_key_user"
            entry["rejected_at"] = datetime.now(timezone.utc).isoformat()
            update_alert_status(
                alert_id,
                status="rejected",
                actor="api_key_user",
                details={"reason": reason},
            )
            return {"status": "rejected", "alert": entry}
    raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found.")


@router.get("/alerts/audit-log")
async def get_alert_audit_log(alert_id: Optional[int] = None, limit: int = 100):
    """Return SQLite audit trail for alert drafts, approvals, and rejections."""
    return {"items": list_alert_audit_log(alert_id=alert_id, limit=limit)}


@router.get("/alerts/audit/export")
async def export_alert_audit_csv(limit: int = Query(500, ge=1, le=5000)):
    """Export immutable alert audit trail as CSV."""
    rows = list_alert_audit_log(limit=limit)
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=["id", "alert_id", "action", "actor", "details", "created_at"],
        extrasaction="ignore",
    )
    writer.writeheader()
    for r in rows:
        writer.writerow(r)
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="hydramind_alert_audit.csv"'},
    )


@router.get("/alerts/{alert_id}/preview")
async def preview_alert_templates(alert_id: int):
    """Dry-run English and Tamil SMS/WhatsApp message preview (never dispatches)."""
    for entry in _ALERTS:
        if entry["id"] == alert_id:
            en_text = (
                f"[PROTOTYPE DRY-RUN] HydraMind {entry['severity']} {entry['type']} "
                f"for {entry['village']}: {entry['message']} Follow official IMD/NDMA advisories."
            )
            ta_text = (
                f"[மாதிரி முன்னோட்டம் / Needs native review] {entry['village']} ({entry['severity']}): "
                f"{entry['message']} அதிகாரப்பூர்வ IMD/NDMA அறிவிப்புகளைப் பின்பற்றவும்."
            )
            return {
                "alert_id": alert_id,
                "dry_run": True,
                "dispatch_enabled": settings.ENABLE_ALERT_DISPATCH,
                "templates": {"en": en_text, "ta": ta_text},
            }
    raise HTTPException(status_code=404, detail=f"Alert {alert_id} not found.")

"""
Lightweight SQLite persistence for HydraMind:
  1. prediction_history — live /predict monitoring log (/api/v1/history)
  2. alerts & alert_audit_log — persisted alert workflow (draft/approved/rejected/dispatched)
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from app.config import settings

DEFAULT_DB_PATH = settings.GRID_CACHE_DIR.parent / "hydramind.sqlite"


def _connect(db_path: Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS prediction_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            district TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            rainfall_mm REAL NOT NULL,
            soil_moisture_pct REAL NOT NULL,
            mean_probability REAL NOT NULL,
            max_probability REAL NOT NULL,
            p95_probability REAL NOT NULL,
            total_cells INTEGER NOT NULL,
            critical_cells INTEGER NOT NULL,
            high_cells INTEGER NOT NULL,
            is_fallback INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            severity TEXT NOT NULL,
            village TEXT NOT NULL,
            message TEXT NOT NULL,
            status TEXT NOT NULL,
            approved_by TEXT,
            rejected_by TEXT,
            dispatched INTEGER NOT NULL DEFAULT 0,
            dispatch_provider TEXT,
            dispatch_note TEXT,
            timestamp TEXT NOT NULL,
            expires_at TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS alert_audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            alert_id INTEGER NOT NULL,
            action TEXT NOT NULL,
            actor TEXT,
            details TEXT,
            timestamp TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def log_prediction(
    *,
    district: str,
    rainfall_mm: float,
    soil_moisture_pct: float,
    mean_probability: float,
    max_probability: float,
    p95_probability: float,
    total_cells: int,
    critical_cells: int,
    high_cells: int,
    is_fallback: bool = False,
    db_path: Path = DEFAULT_DB_PATH,
) -> int:
    ts = datetime.now(timezone.utc).isoformat()
    with _connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO prediction_history (
                district, timestamp, rainfall_mm, soil_moisture_pct,
                mean_probability, max_probability, p95_probability,
                total_cells, critical_cells, high_cells, is_fallback
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                district,
                ts,
                float(rainfall_mm),
                float(soil_moisture_pct),
                float(mean_probability),
                float(max_probability),
                float(p95_probability),
                int(total_cells),
                int(critical_cells),
                int(high_cells),
                int(bool(is_fallback)),
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def get_prediction_history(
    district: Optional[str] = None,
    limit: int = 50,
    db_path: Path = DEFAULT_DB_PATH,
) -> list[dict]:
    limit = max(1, min(limit, 500))
    with _connect(db_path) as conn:
        if district:
            rows = conn.execute(
                """
                SELECT * FROM prediction_history
                WHERE LOWER(district) = LOWER(?)
                ORDER BY id DESC LIMIT ?
                """,
                (district.strip(), limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM prediction_history ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return [dict(r) for r in reversed(rows)]


def save_alert(entry: dict, db_path: Path = DEFAULT_DB_PATH) -> int:
    with _connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO alerts (
                type, severity, village, message, status,
                approved_by, rejected_by, dispatched, dispatch_provider,
                dispatch_note, timestamp, expires_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                entry["type"],
                entry["severity"],
                entry["village"],
                entry["message"],
                entry["status"],
                entry.get("approved_by"),
                entry.get("rejected_by"),
                int(bool(entry.get("dispatched", False))),
                entry.get("dispatch_provider"),
                entry.get("dispatch_note"),
                entry["timestamp"],
                entry["expires_at"],
            ),
        )
        alert_id = int(cur.lastrowid)
        conn.execute(
            "INSERT INTO alert_audit_log (alert_id, action, actor, details, timestamp) VALUES (?, ?, ?, ?, ?)",
            (alert_id, "DRAFT_CREATED", "api_key_user", json.dumps({"village": entry["village"]}), entry["timestamp"]),
        )
        conn.commit()
        return alert_id


def update_alert_status(
    alert_id: int,
    *,
    status: str,
    actor: str,
    dispatched: bool = False,
    dispatch_provider: Optional[str] = None,
    details: Optional[dict] = None,
    db_path: Path = DEFAULT_DB_PATH,
) -> bool:
    ts = datetime.now(timezone.utc).isoformat()
    with _connect(db_path) as conn:
        row = conn.execute("SELECT id FROM alerts WHERE id = ?", (alert_id,)).fetchone()
        if row is None:
            return False
        if status == "approved":
            conn.execute(
                "UPDATE alerts SET status = ?, approved_by = ?, dispatched = ?, dispatch_provider = ? WHERE id = ?",
                (status, actor, int(bool(dispatched)), dispatch_provider, alert_id),
            )
        elif status == "rejected":
            conn.execute(
                "UPDATE alerts SET status = ?, rejected_by = ? WHERE id = ?",
                (status, actor, alert_id),
            )
        else:
            conn.execute("UPDATE alerts SET status = ? WHERE id = ?", (status, alert_id))

        conn.execute(
            "INSERT INTO alert_audit_log (alert_id, action, actor, details, timestamp) VALUES (?, ?, ?, ?, ?)",
            (alert_id, f"STATUS_{status.upper()}", actor, json.dumps(details or {}), ts),
        )
        conn.commit()
        return True


def list_alerts(db_path: Path = DEFAULT_DB_PATH) -> list[dict]:
    with _connect(db_path) as conn:
        rows = conn.execute("SELECT * FROM alerts ORDER BY id ASC").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["dispatched"] = bool(d["dispatched"])
        out.append(d)
    return out


def list_alert_audit_log(
    alert_id: Optional[int] = None,
    limit: int = 100,
    db_path: Path = DEFAULT_DB_PATH,
) -> list[dict]:
    limit = max(1, min(limit, 500))
    with _connect(db_path) as conn:
        if alert_id is not None:
            rows = conn.execute(
                "SELECT * FROM alert_audit_log WHERE alert_id = ? ORDER BY id DESC LIMIT ?",
                (alert_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM alert_audit_log ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return [dict(r) for r in rows]


def save_feedback(
    rating: int,
    comment: str = "",
    actually_affected: str = "unsure",
    district: str = "Nilgiris",
    db_path: Path = DEFAULT_DB_PATH,
) -> int:
    with _connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rating INTEGER NOT NULL,
                comment TEXT NOT NULL DEFAULT '',
                actually_affected TEXT NOT NULL DEFAULT 'unsure',
                district TEXT NOT NULL DEFAULT 'Nilgiris',
                created_at TEXT NOT NULL
            )
            """
        )
        cur = conn.execute(
            "INSERT INTO feedback (rating, comment, actually_affected, district, created_at) VALUES (?, ?, ?, ?, ?)",
            (
                int(rating),
                str(comment or "")[:500],
                str(actually_affected),
                str(district),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def list_feedback(limit: int = 500, db_path: Path = DEFAULT_DB_PATH) -> list[dict]:
    limit = max(1, min(limit, 5000))
    with _connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                rating INTEGER NOT NULL,
                comment TEXT NOT NULL DEFAULT '',
                actually_affected TEXT NOT NULL DEFAULT 'unsure',
                district TEXT NOT NULL DEFAULT 'Nilgiris',
                created_at TEXT NOT NULL
            )
            """
        )
        rows = conn.execute("SELECT * FROM feedback ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]

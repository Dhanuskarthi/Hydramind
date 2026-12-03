"""
Optional PostgreSQL / PostGIS persistence adapter.

When DATABASE_URL is configured (e.g., in docker-compose.yml) and `asyncpg` is
installed, HydraMind persists drafted alerts and prediction audit summaries to
PostGIS. When unset, endpoints degrade gracefully to in-memory/disk storage.
"""
from __future__ import annotations

import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)

_POOL = None


async def init_db_pool() -> Optional[object]:
    global _POOL
    db_url = os.getenv("DATABASE_URL", "").strip()
    if not db_url:
        logger.info("DATABASE_URL not set; running with in-memory + disk cache persistence.")
        return None
    try:
        import asyncpg  # noqa: PLC0415

        _POOL = await asyncpg.create_pool(dsn=db_url, min_size=1, max_size=5, timeout=5)
        logger.info("PostgreSQL/PostGIS pool initialized.")
        return _POOL
    except Exception as exc:  # noqa: BLE001
        logger.warning("PostGIS pool unavailable (%s); continuing without DB.", exc)
        _POOL = None
        return None


async def close_db_pool() -> None:
    global _POOL
    if _POOL is not None:
        await _POOL.close()
        _POOL = None


def get_db_pool():
    return _POOL


async def persist_alert_draft(entry: dict) -> bool:
    """Persist an alert draft to PostGIS `alerts` table if DB pool is active."""
    if _POOL is None:
        return False
    try:
        async with _POOL.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO alerts (type, severity, district, village, message, dispatched)
                VALUES ($1, $2, $3, $4, $5, $6)
                """,
                entry["type"],
                entry["severity"],
                entry.get("district"),
                entry["village"],
                entry["message"],
                False,
            )
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("Failed to persist alert to PostGIS: %s", exc)
        return False

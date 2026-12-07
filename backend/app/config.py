"""
Central configuration for HydraMind.
All values can be overridden via a `.env` file (copy `.env.example` -> `.env`).
"""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

_BACKEND_ROOT = Path(__file__).resolve().parents[1]
_logger = logging.getLogger("hydramind.config")


def load_ensemble_weights(weights_path: Path | None = None) -> tuple[float, float, str]:
    """Load ensemble weights from JSON (defaulting to w_lstm=0.00, w_xgb=1.00 with a warning if missing)."""
    env_override = os.getenv("ENSEMBLE_W_LSTM")
    if env_override is not None:
        w_lstm = max(0.0, min(1.0, float(env_override)))
        return w_lstm, round(1.0 - w_lstm, 4), "env_override"

    target = weights_path or (Path(os.getenv("MODEL_DIR", str(_BACKEND_ROOT / "models"))) / "ensemble_weights.json")
    if not target.exists():
        _logger.warning(
            "Ensemble weights file not found at %s; falling back to w_lstm=0.00, w_xgb=1.00",
            target,
        )
        return 0.0, 1.0, "fallback_default"
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
        prod = payload.get("production_weights", payload)
        w_lstm = max(0.0, min(1.0, float(prod["w_lstm"])))
        w_xgb = max(0.0, min(1.0, float(prod.get("w_xgb", round(1.0 - w_lstm, 4)))))
        src = str(prod.get("weights_source", "validation_selected_synthetic"))
        return w_lstm, w_xgb, src
    except Exception as exc:  # noqa: BLE001
        _logger.warning(
            "Failed to parse ensemble weights at %s (%s); falling back to w_lstm=0.00, w_xgb=1.00",
            target,
            exc,
        )
        return 0.0, 1.0, "fallback_default"


class Settings:
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))

    GRID_SIZE_METERS: int = int(os.getenv("GRID_SIZE_METERS", "150"))
    DEFAULT_DISTRICT: str = os.getenv("DEFAULT_DISTRICT", "The Nilgiris, India")
    MODEL_DIR: Path = Path(os.getenv("MODEL_DIR", str(_BACKEND_ROOT / "models")))
    ENSEMBLE_W_LSTM: float
    ENSEMBLE_W_XGB: float
    ENSEMBLE_WEIGHTS_SOURCE: str
    GRID_CACHE_DIR: Path = Path(os.getenv("GRID_CACHE_DIR", str(_BACKEND_ROOT / "cache" / "grids")))
    ENABLE_BACKGROUND_REFRESH: bool = os.getenv("ENABLE_BACKGROUND_REFRESH", "true").lower() == "true"

    OPENTOPOGRAPHY_API_KEY: str = os.getenv("OPENTOPOGRAPHY_API_KEY", "")
    SENTINEL_HUB_CLIENT_ID: str = os.getenv("SENTINEL_HUB_CLIENT_ID", "")
    SENTINEL_HUB_CLIENT_SECRET: str = os.getenv("SENTINEL_HUB_CLIENT_SECRET", "")
    ALERT_API_KEY: str = os.getenv("ALERT_API_KEY", "")
    ENABLE_ALERT_DISPATCH: bool = os.getenv("ENABLE_ALERT_DISPATCH", "false").lower() == "true"

    ALLOWED_ORIGINS: list = os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,"
        "https://hydramind-enkn.vercel.app,https://hydramind.onrender.com",
    ).split(",")

    RISK_THRESHOLDS = {
        "MINIMAL": 0.0,
        "LOW": 0.25,
        "MEDIUM": 0.45,
        "HIGH": 0.65,
        "CRITICAL": 0.85,
    }

    RISK_WEIGHTS = {
        "dist_to_river": 0.22,
        "elevation": 0.13,
        "drainage_density": 0.10,
        "building_density": 0.08,
        "impervious_pct": 0.07,
        "current_rainfall": 0.25,
        "soil_moisture": 0.15,
    }


def get_storage_mode() -> str:
    """Report whether runtime persistence is backed by Postgres/persistent disk or ephemeral SQLite."""
    if os.getenv("DATABASE_URL") or os.getenv("PERSISTENT_DISK", "").lower() == "true":
        return "persistent"
    if str(settings.GRID_CACHE_DIR).startswith("/var/data"):
        return "persistent"
    return "ephemeral"


settings = Settings()
settings.ENSEMBLE_W_LSTM, settings.ENSEMBLE_W_XGB, settings.ENSEMBLE_WEIGHTS_SOURCE = load_ensemble_weights(
    settings.MODEL_DIR / "ensemble_weights.json"
)

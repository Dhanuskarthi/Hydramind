"""Pluggable rainfall provider interface for HydraMind (Open-Meteo default; IMD/IMERG stub)."""
from __future__ import annotations

import os
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any


class NotConfiguredError(RuntimeError):
    """Raised when an optional external provider lacks credentials or local files."""


class RainfallProvider(ABC):
    name: str = "base"

    @abstractmethod
    def status(self) -> dict[str, Any]:
        """Return provider configuration/freshness status."""


class OpenMeteoRainfallProvider(RainfallProvider):
    name = "open_meteo"

    def status(self) -> dict[str, Any]:
        return {
            "provider": self.name,
            "configured": True,
            "status": "active",
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }


class SecondaryGriddedProvider(RainfallProvider):
    name = "imd_or_gpm_imerg"

    def __init__(self, data_dir: str | None = None):
        self.data_dir = data_dir or os.getenv("SECONDARY_RAINFALL_DIR", "")

    def is_configured(self) -> bool:
        return bool(self.data_dir and os.path.isdir(self.data_dir))

    def get_daily_rain(self, lat: float, lon: float, date_str: str) -> float:
        if not self.is_configured():
            raise NotConfiguredError(
                "IMD gridded / NASA GPM IMERG provider is not configured. "
                "Set SECONDARY_RAINFALL_DIR to a directory of downloaded files (see docs/RAINFALL_PROVIDERS.md)."
            )
        raise NotConfiguredError("No matching gridded file parser invoked for offline stub.")

    def status(self) -> dict[str, Any]:
        return {
            "provider": self.name,
            "configured": self.is_configured(),
            "status": "configured" if self.is_configured() else "not_configured",
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }


def get_provider_statuses() -> dict[str, dict[str, Any]]:
    return {
        "open_meteo": OpenMeteoRainfallProvider().status(),
        "imd_or_gpm_imerg": SecondaryGriddedProvider().status(),
        "glofas_river": {
            "provider": "glofas_river",
            "configured": True,
            "status": "active",
            "checked_at": datetime.now(timezone.utc).isoformat(),
        },
        "cwc_gauges": {
            "provider": "cwc_gauges",
            "configured": False,
            "status": "not_configured",
            "checked_at": datetime.now(timezone.utc).isoformat(),
        },
    }

"""
Fetch & prepare open auxiliary data and detect real event label files.

Checks in order:
  1. ml_models/data/gsi_bhukosh_nilgiris_events.csv  (GSI/NDMA/TN SDMA event points)
  2. ml_models/data/copernicus_ems_flood_extent.geojson (Copernicus EMS flood polygons)
  3. Falls back to ml_models/nilgiris_landslide_dataset.xlsx (SYNTHETIC FALLBACK)

Also fetches real historical daily rainfall from Open-Meteo Archive API
(no login required, CC-BY 4.0) for the 4 Nilgiris Monitoring_Stations if online.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

ML_DIR = Path(__file__).resolve().parent
DATA_DIR = ML_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

GSI_EVENTS_PATH = DATA_DIR / "gsi_bhukosh_nilgiris_events.csv"
COPERNICUS_EXTENT_PATH = DATA_DIR / "copernicus_ems_flood_extent.geojson"
OPENMETEO_STATIONS_PATH = DATA_DIR / "openmeteo_nilgiris_stations.csv"

OPENMETEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"


def detect_label_source() -> tuple[str, Path | None]:
    """Return (provenance_label, path) following Phase B3 preference order."""
    if GSI_EVENTS_PATH.exists():
        return "REAL EVENT POINTS (GSI Bhukosh / NDMA)", GSI_EVENTS_PATH
    if COPERNICUS_EXTENT_PATH.exists():
        return "COPERNICUS EMS FLOOD EXTENT", COPERNICUS_EXTENT_PATH
    return (
        "SYNTHETIC FALLBACK (rule-derived proxy; no GSI/Copernicus file in ml_models/data/)",
        None,
    )


def fetch_openmeteo_station_history(
    start_date: str = "2024-06-01",
    end_date: str = "2024-08-31",
) -> Path | None:
    """Download real daily precipitation & soil moisture for Monitoring_Stations."""
    stations = pd.read_excel(ML_DIR / "nilgiris_landslide_dataset.xlsx", sheet_name="Monitoring_Stations")
    frames = []
    for _, st in stations.iterrows():
        params = {
            "latitude": float(st["Lat"]),
            "longitude": float(st["Lon"]),
            "start_date": start_date,
            "end_date": end_date,
            "daily": "precipitation_sum",
            "hourly": "soil_moisture_0_to_7cm",
            "timezone": "Asia/Kolkata",
        }
        try:
            resp = requests.get(OPENMETEO_ARCHIVE_URL, params=params, timeout=15)
            resp.raise_for_status()
            payload = resp.json()
            daily = payload.get("daily", {})
            hourly = payload.get("hourly", {})
            dates = daily.get("time", [])
            rain = daily.get("precipitation_sum", [])

            # Average hourly soil moisture per day (m3/m3 -> %)
            soil_df = pd.DataFrame({
                "dt": pd.to_datetime(hourly.get("time", [])),
                "sm": hourly.get("soil_moisture_0_to_7cm", []),
            })
            soil_df["date"] = soil_df["dt"].dt.strftime("%Y-%m-%d")
            soil_daily = soil_df.groupby("date")["sm"].mean().to_dict()

            for d, r in zip(dates, rain):
                sm_val = soil_daily.get(d)
                frames.append({
                    "Station_ID": st["Station_ID"],
                    "Location": st["Location"],
                    "Lat": float(st["Lat"]),
                    "Lon": float(st["Lon"]),
                    "Elevation_m": float(st["Elevation_m"]),
                    "Date": d,
                    "Rainfall_mm_24hr": float(r) if r is not None else 0.0,
                    "Soil_Moisture_pct": round(float(sm_val) * 100.0, 2) if sm_val is not None else None,
                    "fetched_at_utc": datetime.now(timezone.utc).isoformat(),
                })
        except Exception as exc:  # noqa: BLE001
            print(f"[fetch_open_data] Open-Meteo fetch failed for {st['Station_ID']}: {exc}")
            return None

    if not frames:
        return None
    out = pd.DataFrame(frames)
    out.to_csv(OPENMETEO_STATIONS_PATH, index=False)
    print(f"[fetch_open_data] Saved {len(out)} real Open-Meteo station-days -> {OPENMETEO_STATIONS_PATH}")
    return OPENMETEO_STATIONS_PATH


def main():
    prov, path = detect_label_source()
    print(f"Detected label source: {prov}")
    if path is None:
        print(
            "  -> To use real labels, place either:\n"
            f"     1) {GSI_EVENTS_PATH}\n"
            f"     2) {COPERNICUS_EXTENT_PATH}\n"
            "     (See ml_models/DATA_SOURCES.md for URLs and licences.)"
        )
    fetch_openmeteo_station_history()


if __name__ == "__main__":
    main()

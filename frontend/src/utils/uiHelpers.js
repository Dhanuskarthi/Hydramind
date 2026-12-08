export const TEMPORAL_TREND_LABEL = "Rainfall trend (informational)";

export const SUPPORTED_MODEL_DISTRICTS = ["nilgiris", "wayanad", "chennai", "kerala"];

const FEATURE_NAME_MAP = {
  rainfall_current_rainfall_mm: "Current rainfall (mm)",
  current_rainfall_mm: "Current rainfall (mm)",
  rainfall_24h_mm: "24h rainfall (mm)",
  rainfall_mm: "Rainfall (mm)",
  soil_moisture_pct: "Soil saturation (%)",
  soil_moisture: "Soil moisture",
  elevation_m: "Elevation (m)",
  slope_deg: "Slope angle (°)",
  river_distance_m: "Distance to river (m)",
  urban_density_pct: "Urban density (%)",
  ndvi: "Vegetation index (NDVI)",
  lulc: "Land cover class",
};

export function formatFeatureName(rawName) {
  if (!rawName) return "Unknown factor";
  const key = String(rawName).trim().toLowerCase();
  if (FEATURE_NAME_MAP[key]) return FEATURE_NAME_MAP[key];
  return String(rawName)
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export function isSupportedDistrict(name) {
  if (!name) return false;
  const lower = String(name).trim().toLowerCase();
  return SUPPORTED_MODEL_DISTRICTS.some((d) => lower.includes(d) || d.includes(lower));
}

export function getUnsupportedDistrictMessage(name) {
  if (!name || isSupportedDistrict(name)) return null;
  return `150m terrain risk grid is only trained for Nilgiris, Wayanad, Chennai, and Kerala. Showing Open-Meteo weather only for "${name}".`;
}

export function getBannerState({ loading, isDemoData, backendOffline, wakeElapsedSec = 0, lastUpdated = null, weightsLabel = "0.00 LSTM / 1.00 XGBoost (synthetic-val)" }) {
  const disclaimer = "Research prototype, not an official warning system. Follow IMD/NDMA/district administration alerts.";
  if (loading && isDemoData) {
    return {
      mode: "waking",
      badge: `Live data is still loading - server is waking up${wakeElapsedSec > 0 ? ` (${wakeElapsedSec}s)` : ""}`,
      statusTag: "DEMO / SAMPLE DATA – not real alerts",
      detail: null,
      showRetry: true,
      disclaimer,
    };
  }
  if (backendOffline || isDemoData) {
    return {
      mode: "offline",
      badge: "Live data is still loading - server is waking up",
      statusTag: "DEMO / SAMPLE DATA – not real alerts",
      detail: "Showing baseline sample data",
      showRetry: true,
      disclaimer,
    };
  }
  const timeStr = lastUpdated
    ? new Date(lastUpdated).toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour: "2-digit", minute: "2-digit" })
    : "just now";
  return {
    mode: "live",
    badge: "LIVE BACKEND",
    statusTag: `Updated ${timeStr} IST`,
    detail: `Weights: ${weightsLabel}`,
    showRetry: false,
    disclaimer,
  };
}

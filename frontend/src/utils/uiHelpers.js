export const TEMPORAL_TREND_LABEL = "Rainfall trend (informational, not in score)";

export const SUPPORTED_MODEL_DISTRICTS = ["nilgiris", "wayanad", "chennai", "kerala"];

/** 5-step colour-blind-safe risk palette (icon + label + WCAG >= 4.5:1 foreground). */
export const RISK_PALETTE = [
  { key: "LOW", label: "Low", min: 0, max: 0.25, icon: "●", hex: "#0f766e", badgeBg: "#ccfbf1", badgeFg: "#115e59" },
  { key: "MODERATE", label: "Moderate", min: 0.25, max: 0.45, icon: "◆", hex: "#0369a1", badgeBg: "#e0f2fe", badgeFg: "#075985" },
  { key: "ELEVATED", label: "Elevated", min: 0.45, max: 0.65, icon: "▲", hex: "#b45309", badgeBg: "#fef3c7", badgeFg: "#92400e" },
  { key: "HIGH", label: "High", min: 0.65, max: 0.85, icon: "■", hex: "#c2410c", badgeBg: "#ffedd5", badgeFg: "#9a3412" },
  { key: "CRITICAL", label: "Critical", min: 0.85, max: 1.0, icon: "⚠", hex: "#b91c1c", badgeBg: "#fee2e2", badgeFg: "#991b1b" },
];

export function getRiskStep(score = 0) {
  const s = Math.max(0, Math.min(1, Number(score) || 0));
  if (s >= 0.85) return RISK_PALETTE[4];
  if (s >= 0.65) return RISK_PALETTE[3];
  if (s >= 0.45) return RISK_PALETTE[2];
  if (s >= 0.25) return RISK_PALETTE[1];
  return RISK_PALETTE[0];
}

export function getInitialTheme() {
  try {
    if (typeof window !== "undefined" && window.localStorage) {
      const saved = window.localStorage.getItem("hydramind_theme");
      if (saved === "light" || saved === "dark") return saved;
    }
  } catch {
    // Ignore storage errors (private browsing / SSR / Node tests)
  }
  return "light";
}

export function saveTheme(theme) {
  try {
    if (typeof window !== "undefined" && window.localStorage) {
      window.localStorage.setItem("hydramind_theme", theme);
    }
  } catch {
    // Ignore storage errors
  }
}

const FEATURE_NAME_MAP = {
  rainfall_current_rainfall_mm: "Current rainfall (mm)",
  current_rainfall_mm: "Current rainfall (mm)",
  rainfall_24h_mm: "24h rainfall (mm)",
  rainfall_mm: "Rainfall (mm)",
  soil_moisture_pct: "Soil saturation (%)",
  rainfall_soil_moisture_pct: "Soil saturation (%)",
  soil_moisture: "Soil moisture",
  elevation_m: "Elevation (m)",
  slope_deg: "Slope angle (°)",
  dist_to_river_m: "Distance to river (m)",
  river_distance_m: "Distance to river (m)",
  dist_to_drain_m: "Distance to drain (m)",
  drainage_density: "Drainage density",
  urban_density_pct: "Urban density (%)",
  building_density: "Building density",
  road_density: "Road density",
  soil_clay_pct: "Soil clay (%)",
  soil_sand_pct: "Soil sand (%)",
  soil_permeability: "Soil permeability",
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

export function getBannerState({
  loading,
  isDemoData,
  backendOffline,
  wakeElapsedSec = 0,
  lastUpdated = null,
  weightsLabel = "0.00 LSTM / 1.00 XGBoost (synthetic-val)",
}) {
  const disclaimer = "Research prototype. Not an official warning system. Follow IMD/NDMA/district alerts.";
  if (loading && isDemoData) {
    return {
      mode: "waking",
      pillText: `Waking server${wakeElapsedSec > 0 ? ` ${wakeElapsedSec}s` : ""}`,
      badge: `Live data is still loading - server is waking up${wakeElapsedSec > 0 ? ` (${wakeElapsedSec}s)` : ""}`,
      statusTag: "SAMPLE DATA",
      detail: "Showing cached Nilgiris sample grid while backend wakes.",
      showRetry: true,
      disclaimer,
    };
  }
  if (backendOffline || isDemoData) {
    return {
      mode: "sample",
      pillText: "SAMPLE DATA",
      badge: "Live data is still loading - server is waking up",
      statusTag: "SAMPLE DATA",
      detail: "Showing cached Nilgiris sample grid (not live alerts).",
      showRetry: true,
      disclaimer,
    };
  }
  const timeStr = lastUpdated
    ? new Date(lastUpdated).toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour: "2-digit", minute: "2-digit", hour12: false })
    : "just now";
  return {
    mode: "live",
    pillText: `LIVE • ${timeStr} IST`,
    badge: `LIVE • ${timeStr} IST`,
    statusTag: `Updated ${timeStr} IST`,
    detail: `Weights: ${weightsLabel}`,
    showRetry: false,
    disclaimer,
  };
}

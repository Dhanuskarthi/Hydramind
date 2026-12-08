const envUrl = import.meta.env ? import.meta.env.VITE_API_URL : undefined;
const BASE_URL = envUrl !== undefined
  ? envUrl
  : (typeof window !== "undefined" && (window.location.port === "3001" || window.location.port === "3000") ? "http://localhost:8000" : "");

async function fetchWithTimeout(url, options = {}) {
  const { timeout = 25000, fetchFn = fetch, ...fetchOpts } = options;
  const controller = new AbortController();
  const id = setTimeout(() => controller.abort(), timeout);
  try {
    const response = await fetchFn(url, { ...fetchOpts, signal: controller.signal });
    clearTimeout(id);
    return response;
  } catch (error) {
    clearTimeout(id);
    throw error;
  }
}

export async function fetchRiskMap(district, options = {}) {
  const { timeout = 25000, fetchFn = fetch } = options;
  try {
    const res = await fetchWithTimeout(`${BASE_URL}/api/v1/predict?district_name=${encodeURIComponent(district)}`, {
      method: "POST",
      timeout,
      fetchFn,
    });
    if (!res.ok) throw new Error(`Risk map predict failed: ${res.status}`);
    const data = await res.json();
    return data;
  } catch (err) {
    console.warn("Backend warming up or offline, returning graceful fallback:", err.message);
    return {
      district: district,
      is_offline_fallback: true,
      fallback_reason: err.name === "AbortError" ? "timeout_25s" : err.message,
      risk_map: { type: "FeatureCollection", features: [] },
      severity: { severity_score: 0.35, alert_level: "MONITORING" },
      affected_areas: { villages_at_risk: [], infrastructure: {} },
      rescue_priorities: [],
      alerts: [],
    };
  }
}

export async function fetchAlerts() {
  try {
    const res = await fetchWithTimeout(`${BASE_URL}/api/v1/alerts`);
    if (!res.ok) throw new Error(`Alerts request failed: ${res.status}`);
    return res.json();
  } catch (err) {
    return [];
  }
}

export async function fetchVillages(district) {
  try {
    const res = await fetchWithTimeout(`${BASE_URL}/api/v1/villages/${encodeURIComponent(district)}`);
    if (!res.ok) throw new Error(`Villages request failed: ${res.status}`);
    return res.json();
  } catch (err) {
    return { villages: [] };
  }
}

export async function wakeBackend() {
  try {
    const res = await fetchWithTimeout(`${BASE_URL}/health`, { timeout: 65000 });
    if (!res.ok) return { ok: false };
    return res.json();
  } catch (err) {
    return { ok: false };
  }
}

export async function fetchHistory(district = "", limit = 20) {
  try {
    const q = new URLSearchParams({ limit: String(limit) });
    if (district) q.set("district", district);
    const res = await fetchWithTimeout(`${BASE_URL}/api/v1/history?${q.toString()}`, { timeout: 10000 });
    if (!res.ok) throw new Error(`History request failed: ${res.status}`);
    return res.json();
  } catch (err) {
    return { items: [] };
  }
}

export async function fetchCurrentConditions(lat, lon) {
  try {
    const res = await fetchWithTimeout(`${BASE_URL}/api/v1/current-conditions/${lat}/${lon}`);
    if (!res.ok) throw new Error(`Conditions request failed: ${res.status}`);
    return res.json();
  } catch (err) {
    return {};
  }
}

export async function fetchHistoricalSatellites() {
  try {
    const res = await fetchWithTimeout(`${BASE_URL}/api/v1/historical-satellites`);
    if (!res.ok) throw new Error(`Historical satellites failed: ${res.status}`);
    return res.json();
  } catch (err) {
    return [];
  }
}

export async function fetchHistoricalSatelliteEvent(eventId) {
  try {
    const res = await fetchWithTimeout(`${BASE_URL}/api/v1/historical-satellites/${eventId}`);
    if (!res.ok) throw new Error(`Satellite event failed: ${res.status}`);
    return res.json();
  } catch (err) {
    return null;
  }
}

export async function fetchModelStatus() {
  try {
    const res = await fetchWithTimeout(`${BASE_URL}/api/v1/model-status`, { timeout: 10000 });
    if (!res.ok) throw new Error(`Model status failed: ${res.status}`);
    return res.json();
  } catch (err) {
    return { xgboost: "offline", lstm: "offline", unet: "offline" };
  }
}

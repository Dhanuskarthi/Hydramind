import test from "node:test";
import assert from "node:assert/strict";
import {
  TEMPORAL_TREND_LABEL,
  formatFeatureName,
  getBannerState,
  getUnsupportedDistrictMessage,
  isSupportedDistrict,
} from "../src/utils/uiHelpers.js";
import { fetchRiskMap } from "../src/services/api.js";

test("getBannerState covers waking, offline, and live states with disclaimer", () => {
  const waking = getBannerState({ loading: true, isDemoData: true, backendOffline: false, wakeElapsedSec: 12 });
  assert.equal(waking.mode, "waking");
  assert.match(waking.badge, /Live data is still loading - server is waking up.*12s/);
  assert.equal(waking.showRetry, true);
  assert.match(waking.statusTag, /DEMO \/ SAMPLE DATA/);
  assert.match(waking.disclaimer, /Research prototype, not an official warning system/);

  const offline = getBannerState({ loading: false, isDemoData: true, backendOffline: true });
  assert.equal(offline.mode, "offline");
  assert.equal(offline.showRetry, true);
  assert.match(offline.badge, /Live data is still loading - server is waking up/);

  const live = getBannerState({
    loading: false,
    isDemoData: false,
    backendOffline: false,
    lastUpdated: "2026-12-08T10:00:00Z",
  });
  assert.equal(live.mode, "live");
  assert.equal(live.showRetry, false);
  assert.match(live.statusTag, /IST/);
  assert.match(live.detail, /0\.00 LSTM \/ 1\.00 XGBoost \(synthetic-val\)/);
});

test("TEMPORAL_TREND_LABEL marks LSTM output as informational", () => {
  assert.equal(TEMPORAL_TREND_LABEL, "Rainfall trend (informational)");
});

test("unsupported district returns honest notice while supported districts return null", () => {
  assert.equal(isSupportedDistrict("Nilgiris"), true);
  assert.equal(isSupportedDistrict("Wayanad"), true);
  assert.equal(getUnsupportedDistrictMessage("Nilgiris"), null);
  const msg = getUnsupportedDistrictMessage("Tokyo");
  assert.ok(msg);
  assert.match(msg, /only trained for Nilgiris, Wayanad, Chennai, and Kerala/);
});

test("formatFeatureName converts raw SHAP identifiers to plain language", () => {
  assert.equal(formatFeatureName("rainfall_current_rainfall_mm"), "Current rainfall (mm)");
  assert.equal(formatFeatureName("soil_moisture_pct"), "Soil saturation (%)");
});

test("fetchRiskMap handles delayed/504 /predict with sample-data fallback and waking banner", async () => {
  const res504 = await fetchRiskMap("Nilgiris", {
    fetchFn: async () => ({ ok: false, status: 504 }),
  });
  assert.equal(res504.is_offline_fallback, true);
  const banner504 = getBannerState({ loading: false, isDemoData: true, backendOffline: true });
  assert.equal(banner504.showRetry, true);
  assert.match(banner504.badge, /Live data is still loading - server is waking up/);

  const resTimeout = await fetchRiskMap("Nilgiris", {
    timeout: 15,
    fetchFn: (_url, { signal }) =>
      new Promise((_resolve, reject) => {
        signal.addEventListener("abort", () => {
          const err = new Error("Aborted");
          err.name = "AbortError";
          reject(err);
        });
      }),
  });
  assert.equal(resTimeout.is_offline_fallback, true);
  assert.equal(resTimeout.fallback_reason, "timeout_25s");
});

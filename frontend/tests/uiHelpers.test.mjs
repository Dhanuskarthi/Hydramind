import test from "node:test";
import assert from "node:assert/strict";
import {
  RISK_PALETTE,
  TEMPORAL_TREND_LABEL,
  formatFeatureName,
  getBannerState,
  getInitialTheme,
  getRiskStep,
  getUnsupportedDistrictMessage,
  isSupportedDistrict,
  saveTheme,
} from "../src/utils/uiHelpers.js";
import { fetchRiskMap } from "../src/services/api.js";

test("getBannerState covers waking, sample, and live states with disclaimer", () => {
  const waking = getBannerState({ loading: true, isDemoData: true, backendOffline: false, wakeElapsedSec: 12 });
  assert.equal(waking.mode, "waking");
  assert.match(waking.pillText, /Waking server 12s/);
  assert.match(waking.badge, /Live data is still loading - server is waking up.*12s/);
  assert.equal(waking.showRetry, true);
  assert.equal(waking.statusTag, "SAMPLE DATA");
  assert.match(waking.disclaimer, /Research prototype\. Not an official warning system/);

  const sample = getBannerState({ loading: false, isDemoData: true, backendOffline: true });
  assert.equal(sample.mode, "sample");
  assert.equal(sample.pillText, "SAMPLE DATA");
  assert.equal(sample.statusTag, "SAMPLE DATA");
  assert.equal(sample.showRetry, true);

  const live = getBannerState({
    loading: false,
    isDemoData: false,
    backendOffline: false,
    lastUpdated: "2026-12-08T10:00:00Z",
  });
  assert.equal(live.mode, "live");
  assert.equal(live.showRetry, false);
  assert.match(live.pillText, /^LIVE • .*IST$/);
  assert.match(live.detail, /0\.00 LSTM \/ 1\.00 XGBoost \(synthetic-val\)/);
});

test("RISK_PALETTE provides 5 colour-blind-safe steps with icons and labels", () => {
  assert.equal(RISK_PALETTE.length, 5);
  assert.equal(getRiskStep(0.1).label, "Low");
  assert.equal(getRiskStep(0.9).label, "Critical");
  assert.ok(getRiskStep(0.9).icon);
});

test("theme persistence guards localStorage errors safely", () => {
  assert.equal(getInitialTheme(), "light");
  const prevWindow = globalThis.window;
  try {
    globalThis.window = {
      localStorage: {
        getItem() { throw new Error("blocked"); },
        setItem() { throw new Error("blocked"); },
      },
    };
    assert.equal(getInitialTheme(), "light");
    assert.doesNotThrow(() => saveTheme("dark"));
  } finally {
    globalThis.window = prevWindow;
  }
});

test("TEMPORAL_TREND_LABEL marks LSTM output as informational", () => {
  assert.equal(TEMPORAL_TREND_LABEL, "Rainfall trend (informational, not in score)");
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

import { getInitialLang, saveLang, t } from "../src/utils/i18n.js";

test("i18n translates static UI keys and guards localStorage", () => {
  assert.equal(t("en", "mapTab"), "Map");
  assert.equal(t("ta", "mapTab"), "வரைபடம்");
  assert.equal(getInitialLang(), "en");
  assert.doesNotThrow(() => saveLang("ta"));
});

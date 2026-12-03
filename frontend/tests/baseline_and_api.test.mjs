import test from "node:test";
import assert from "node:assert/strict";
import {
  NILGIRIS_BASELINE_DATA,
  NILGIRIS_BASELINE_ALERTS,
  NILGIRIS_BASELINE_VILLAGES,
} from "../src/services/baselineData.js";

test("baselineData is explicitly tagged as demo with static timestamp", () => {
  assert.equal(NILGIRIS_BASELINE_DATA.metadata.is_demo, true);
  assert.equal(NILGIRIS_BASELINE_DATA.metadata.data_source, "demo_baseline");
  assert.equal(NILGIRIS_BASELINE_DATA.metadata.timestamp, "2026-01-01T00:00:00Z");
  assert.ok(NILGIRIS_BASELINE_DATA.features.length > 0);
});

test("baseline alerts clearly carry DEMO / SAMPLE DATA prefix", () => {
  assert.ok(NILGIRIS_BASELINE_ALERTS.length >= 1);
  for (const alert of NILGIRIS_BASELINE_ALERTS) {
    assert.equal(alert.is_demo, true);
    assert.ok(alert.headline.includes("[DEMO / SAMPLE DATA]"));
  }
});

test("baseline villages contain expected Nilgiris settlements", () => {
  const names = NILGIRIS_BASELINE_VILLAGES.map((v) => v.name);
  assert.ok(names.includes("Coonoor"));
  assert.ok(names.includes("Kallar"));
});

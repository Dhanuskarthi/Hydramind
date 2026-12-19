import React, { useState, useEffect } from "react";
import { fetchHistory } from "../services/api.js";
import { TEMPORAL_TREND_LABEL, formatFeatureName, getRiskStep } from "../utils/uiHelpers.js";

function MiniSparkline({ values = [] }) {
  if (!values || values.length < 2) return null;
  const max = Math.max(...values, 1);
  const min = Math.min(...values, 0);
  const span = max - min || 1;
  const w = 180;
  const h = 34;
  const pts = values
    .map((v, i) => {
      const x = (i / (values.length - 1)) * w;
      const y = h - ((v - min) / span) * (h - 6) - 3;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} aria-label="Recent rainfall trend sparkline" className="clean-sparkline">
      <polyline fill="none" stroke="currentColor" strokeWidth="2" points={pts} />
    </svg>
  );
}

export default function DetailsDrawer({ cell, isDemoData, lastUpdated, temporalTrend, onClose }) {
  const [sheetSize, setSheetSize] = useState("half"); // peek | half | full (mobile)
  const [historyRain, setHistoryRain] = useState([]);

  useEffect(() => {
    let active = true;
    fetchHistory("", 10)
      .then((rows) => {
        if (!active || !Array.isArray(rows)) return;
        const vals = rows
          .slice(0, 10)
          .reverse()
          .map((r) => Number(r.rainfall_mm ?? r.peak_rainfall_mm ?? 0));
        if (vals.length >= 2) setHistoryRain(vals);
      })
      .catch(() => {});
    return () => { active = false; };
  }, [cell]);

  if (!cell) return null;

  const prob = Number(cell.risk_score ?? cell.flood_probability ?? 0);
  const step = getRiskStep(prob);
  const pct = Math.round(prob * 100);
  const conf = cell.confidence_tag || (isDemoData ? "SAMPLE" : "MEDIUM");
  const drivers = Array.isArray(cell.top_drivers) ? cell.top_drivers.slice(0, 3) : [];
  const updatedStr = lastUpdated
    ? new Date(lastUpdated).toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour: "2-digit", minute: "2-digit", hour12: false }) + " IST"
    : "Sample baseline";
  const trendVal = temporalTrend != null ? `${Math.round(Number(temporalTrend) * 100)}%` : "0%";

  return (
    <aside
      className={`clean-details-drawer sheet-${sheetSize}`}
      aria-label="Selected area risk details"
    >
      <div className="drawer-mobile-handle">
        <button
          type="button"
          className="sheet-size-btn"
          onClick={() => setSheetSize((s) => (s === "peek" ? "half" : s === "half" ? "full" : "peek"))}
          aria-label="Cycle details sheet height"
        >
          {sheetSize === "peek" ? "▲ Expand" : sheetSize === "half" ? "▲ Full" : "▼ Peek"}
        </button>
      </div>

      <div className="drawer-header">
        <div>
          <span className="drawer-eyebrow">{isDemoData ? "SAMPLE DATA • SELECTED CELL" : "SELECTED GRID CELL (150m)"}</span>
          <h2>{cell.name || cell.village || "Nilgiris Terrain Cell"}</h2>
        </div>
        <button type="button" className="clean-icon-btn" onClick={onClose} aria-label="Close cell details">✕</button>
      </div>

      <div className="drawer-risk-hero" style={{ borderColor: step.hex, background: isDemoData ? "var(--sample-bg)" : undefined }}>
        <div className="risk-hero-top">
          <span className="risk-pill-accessible" style={{ background: step.badgeBg, color: step.badgeFg }}>
            <span aria-hidden="true">{step.icon}</span> {step.label.toUpperCase()} RISK
          </span>
          {isDemoData && <span className="sample-inline-tag">SAMPLE DATA</span>}
        </div>
        <div className="risk-hero-metrics">
          <div>
            <div className="hero-prob">{pct}%</div>
            <div className="hero-caption">Calibrated probability (Platt-scaled)</div>
          </div>
          <div className="hero-meta-col">
            <span>Confidence: <strong>{conf}</strong></span>
            <span>Updated: <strong>{updatedStr}</strong></span>
            {Array.isArray(cell.probability_interval) && (
              <span>
                Range: <strong>{Math.round(cell.probability_interval[0] * 100)}–{Math.round(cell.probability_interval[1] * 100)}%</strong>{" "}
                {cell.interval_provenance === "synthetic labels"
                  ? "uncertainty estimate (synthetic calibration)"
                  : "uncertainty estimate (limited data)"}
              </span>
            )}
          </div>
        </div>
      </div>

      <div className="drawer-section">
        <h3>Top 3 Contributing Factors</h3>
        {drivers.length > 0 ? (
          <ul className="driver-list">
            {drivers.map((d, i) => (
              <li key={i} className="driver-row">
                <span>{formatFeatureName(d.feature)} ({d.value})</span>
                <strong className={d.shap >= 0 ? "driver-up" : "driver-down"}>
                  {d.shap >= 0 ? "+" : ""}{d.shap}
                </strong>
              </li>
            ))}
          </ul>
        ) : (
          <p className="muted-caption">
            Rainfall ({cell.rainfall_mm != null ? `${Number(cell.rainfall_mm).toFixed(1)} mm` : "N/A"}), Elevation ({cell.elevation_m != null ? `${Math.round(cell.elevation_m)} m` : "N/A"}), Slope ({cell.slope_deg != null ? `${Math.round(cell.slope_deg)}°` : "N/A"}).
          </p>
        )}
      </div>

      <div className="drawer-section">
        <h3>Terrain &amp; Indicative Estimates</h3>
        <div className="kv-grid">
          <div className="kv-item">
            <span className="kv-label">Indicative water depth</span>
            <strong>{cell.indicative_depth_m != null ? `${cell.indicative_depth_m} m` : `${(prob * 1.4).toFixed(1)} m (est.)`}</strong>
          </div>
          <div className="kv-item">
            <span className="kv-label">Indicative time-to-surge</span>
            <strong>{prob >= 0.75 ? "1–3 hrs (est.)" : prob >= 0.45 ? "3–6 hrs (est.)" : "> 6 hrs (est.)"}</strong>
          </div>
          <div className="kv-item">
            <span className="kv-label">Stream distance</span>
            <strong>{cell.dist_to_river_m != null ? `${Math.round(cell.dist_to_river_m)} m` : "N/A"}</strong>
          </div>
          <div className="kv-item">
            <span className="kv-label">Slope / Elevation</span>
            <strong>{cell.slope_deg != null ? `${Math.round(cell.slope_deg)}°` : "N/A"} / {cell.elevation_m != null ? `${Math.round(cell.elevation_m)} m` : "N/A"}</strong>
          </div>
        </div>
      </div>

      <div className="drawer-section">
        <div className="trend-row">
          <span>{TEMPORAL_TREND_LABEL}</span>
          <strong>{trendVal}</strong>
        </div>
        <MiniSparkline values={historyRain} />
      </div>
    </aside>
  );
}

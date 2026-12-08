import React, { useState } from "react";
import { RISK_PALETTE } from "../utils/uiHelpers.js";

export default function LeftLayersPanel({
  isOpen,
  onToggleOpen,
  riskVisible,
  onRiskToggle,
  windParticlesVisible,
  onWindParticlesToggle,
  osmInfra,
  onOsmInfraToggle,
  mapStyle,
  onMapStyleChange,
}) {
  const [legendExpanded, setLegendExpanded] = useState(false);

  return (
    <aside className={`clean-left-panel ${isOpen ? "open" : "collapsed"}`} aria-label="Map layers and legend">
      <button
        type="button"
        className="left-panel-toggle"
        onClick={onToggleOpen}
        aria-expanded={isOpen}
      >
        <span>{isOpen ? "◀ Hide Layers" : "⚙ Layers & Legend"}</span>
      </button>

      {isOpen && (
        <div className="left-panel-body">
          <div className="left-section">
            <div className="left-section-title">Overlays</div>
            <label className="left-check-row">
              <input type="checkbox" checked={riskVisible} onChange={(e) => onRiskToggle(e.target.checked)} />
              <span>Flood &amp; Landslide Grid (150m)</span>
            </label>
            <label className="left-check-row">
              <input type="checkbox" checked={windParticlesVisible} onChange={(e) => onWindParticlesToggle(e.target.checked)} />
              <span>Wind Particles</span>
            </label>
            <label className="left-check-row">
              <input type="checkbox" checked={osmInfra.hospitals} onChange={(e) => onOsmInfraToggle("hospitals", e.target.checked)} />
              <span>Hospitals (OSM)</span>
            </label>
            <label className="left-check-row">
              <input type="checkbox" checked={osmInfra.shelters} onChange={(e) => onOsmInfraToggle("shelters", e.target.checked)} />
              <span>Shelters (OSM)</span>
            </label>
            <label className="left-check-row">
              <input type="checkbox" checked={osmInfra.rivers} onChange={(e) => onOsmInfraToggle("rivers", e.target.checked)} />
              <span>Rivers &amp; Drains (OSM)</span>
            </label>
          </div>

          <div className="left-section">
            <div className="left-section-title">Basemap</div>
            {[
              { id: "osm", label: "Standard (OSM)" },
              { id: "dark", label: "Dark Slate" },
              { id: "satellite", label: "Satellite Imagery" },
            ].map((b) => (
              <label key={b.id} className="left-check-row">
                <input type="radio" name="clean-basemap" checked={mapStyle === b.id} onChange={() => onMapStyleChange(b.id)} />
                <span>{b.label}</span>
              </label>
            ))}
          </div>

          <div className="left-section">
            <button
              type="button"
              className="legend-compact-bar"
              onClick={() => setLegendExpanded((v) => !v)}
              aria-expanded={legendExpanded}
            >
              <span className="legend-bar-labels">
                <span>Low</span>
                <span className="legend-gradient-strip" aria-hidden="true" />
                <span>Critical</span>
              </span>
              <span className="legend-expand-hint">{legendExpanded ? "▲" : "▼"}</span>
            </button>

            {legendExpanded && (
              <ul className="legend-steps-list">
                {RISK_PALETTE.map((step) => (
                  <li key={step.key} className="legend-step-item">
                    <span className="legend-step-badge" style={{ background: step.badgeBg, color: step.badgeFg }}>
                      <span aria-hidden="true">{step.icon}</span> {step.label}
                    </span>
                    <span className="legend-step-range">
                      {Math.round(step.min * 100)}–{Math.round(step.max * 100)}%
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}

      {!isOpen && (
        <button
          type="button"
          className="compact-legend-pill"
          onClick={onToggleOpen}
          title="Expand layers and risk legend"
        >
          <span>Low</span>
          <span className="legend-gradient-strip" aria-hidden="true" />
          <span>Critical</span>
        </button>
      )}
    </aside>
  );
}

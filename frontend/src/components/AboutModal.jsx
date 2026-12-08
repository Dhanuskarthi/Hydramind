import React from "react";

export default function AboutModal({ isOpen, onClose }) {
  if (!isOpen) return null;

  return (
    <div className="clean-modal-backdrop" onClick={onClose} role="dialog" aria-modal="true" aria-labelledby="about-modal-title">
      <div className="clean-modal" onClick={(e) => e.stopPropagation()}>
        <div className="clean-modal-header">
          <h2 id="about-modal-title">How HydraMind Was Trained &amp; Known Limits</h2>
          <button type="button" className="clean-icon-btn" onClick={onClose} aria-label="Close About dialog">✕</button>
        </div>

        <div className="clean-modal-body">
          <div className="clean-callout neutral">
            <strong>Research Prototype Disclaimer:</strong> HydraMind is not an official early warning system. Always follow official IMD, NDMA, and district administration bulletins.
          </div>

          <h3>1. Model Architecture &amp; Weights</h3>
          <ul>
            <li><strong>Active Production Model:</strong> XGBoost spatial classifier (`1.00` weight, Platt-calibrated, 12 terrain &amp; weather features on a 150 m grid).</li>
            <li><strong>LSTM Time-Series:</strong> `0.00` weight in production (`validation_selected_synthetic`); shown strictly as an informational rainfall trend sparkline.</li>
            <li><strong>U-Net (Sentinel-1 SAR):</strong> Disabled (`no weights` bundled in runtime).</li>
          </ul>

          <h3>2. Synthetic Benchmark vs Real Events (`docs/metrics.md`)</h3>
          <ul>
            <li><strong>Synthetic Proxy Training:</strong> Spatial `GroupKFold` (`n=2,018` synthetic rows) achieves XGBoost `F1 = 0.590 [0.546, 0.632]`, `ROC-AUC = 0.846 [0.826, 0.867]`.</li>
            <li><strong>Real Open-Meteo Archive (`2018–2025` Jun–Dec):</strong> `6,848` raw station-days (`6,624` 7-day sequences) across 4 Nilgiris stations (`RS01`–`RS04`).</li>
            <li><strong>Verified Real Positives:</strong> Only `2` verified (`verified == "yes"`) in-district events (`Train: 1`, `Val: 1`, `Test: 0`). `2019-08-08 Ooty` (`partial`) and `2024-07-30 Wayanad` (`out_of_district`) are excluded from Nilgiris positive labels.</li>
            <li><strong>Real-Data Verdict:</strong> Headline Test F1/ROC-AUC are refused (`insufficient positives`, `&lt; 5`). The single out-of-sample event (`2023-11-23 Coonoor`, `17.80 mm`) ranked at `93.4%` (`0.0006` prob) — too few events to draw a statistical conclusion.</li>
          </ul>

          <h3>3. Key Limitations</h3>
          <ul>
            <li>Single-point Open-Meteo grid cells can under-report localised orographic cloudburst rainfall.</li>
            <li>Station coordinates stand in for exact landslide/flood polygons, and no negative-label audit exists on non-event days.</li>
            <li>Render free-tier SQLite storage is ephemeral; drafted alerts and history reset on redeploy, and alert dispatch is disabled (`prototype`).</li>
          </ul>
        </div>

        <div className="clean-modal-footer">
          <button type="button" className="clean-btn-primary" onClick={onClose}>Close</button>
        </div>
      </div>
    </div>
  );
}

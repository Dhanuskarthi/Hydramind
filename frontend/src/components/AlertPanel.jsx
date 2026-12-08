import React from "react";

const SEVERITY_CLASS = {
  CRITICAL: "alert-critical",
  HIGH: "alert-high",
  MEDIUM: "alert-medium",
  LOW: "alert-low",
};

const STATUS_LABEL = {
  approved: "Approved",
  rejected: "Rejected",
  draft: "Draft",
};

export default function AlertPanel({ alerts = [] }) {
  return (
    <div className="panel alert-panel">
      <div className="alert-panel-header">
        <h4>Incident Alert Queue</h4>
        <span className="alert-dispatch-badge" role="note">
          Dispatch is not enabled (prototype)
        </span>
      </div>
      <p className="alert-prototype-note">
        Alerts shown below are local workflow drafts only. No SMS, email, or external broadcast is sent.
      </p>
      {alerts.length === 0 && <p className="muted">No active draft alerts for this district.</p>}
      <div className="alert-list">
        {alerts.map((a) => {
          const status = (a.status || "draft").toLowerCase();
          const actor = a.approved_by || a.rejected_by || a.reviewed_by || "Unassigned reviewer";
          const when = a.reviewed_at || a.updated_at || a.created_at || a.timestamp || "Pending timestamp";
          return (
            <div key={a.id} className={`alert-card ${SEVERITY_CLASS[a.severity] || ""}`}>
              <div className="alert-card-top">
                <strong>{a.village || a.district || "District Cell"}</strong>
                <div className="alert-badges">
                  <span className={`alert-sev-badge sev-${(a.severity || "MEDIUM").toLowerCase()}`}>
                    {a.severity || "MEDIUM"}
                  </span>
                  <span className={`alert-status-pill status-${status}`}>
                    {STATUS_LABEL[status] || status}
                  </span>
                </div>
              </div>
              <p className="alert-message">{a.message}</p>
              <div className="alert-meta">
                <span>Reviewer: {actor}</span>
                <span>Updated: {when}</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

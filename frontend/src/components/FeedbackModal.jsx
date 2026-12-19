import React, { useState } from "react";

export default function FeedbackModal({ isOpen, onClose, district = "Nilgiris" }) {
  const [rating, setRating] = useState(5);
  const [actuallyAffected, setActuallyAffected] = useState("unsure");
  const [comment, setComment] = useState("");
  const [status, setStatus] = useState("idle"); // idle | saving | saved | error

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setStatus("saving");
    try {
      const res = await fetch("/api/v1/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          rating,
          comment,
          actually_affected: actuallyAffected,
          district,
        }),
      });
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `HTTP ${res.status}`);
      }
      setStatus("saved");
      setComment("");
    } catch (err) {
      setStatus(err?.message && !err.message.startsWith("HTTP ") ? err.message : "error");
    }
  };

  return (
    <div className="clean-modal-backdrop" onClick={onClose} role="dialog" aria-modal="true" aria-labelledby="feedback-modal-title">
      <div className="clean-modal" onClick={(e) => e.stopPropagation()}>
        <div className="clean-modal-header">
          <h2 id="feedback-modal-title">Citizen &amp; Planner Feedback ({district})</h2>
          <button type="button" className="clean-icon-btn" onClick={onClose} aria-label="Close Feedback dialog">✕</button>
        </div>

        <form onSubmit={handleSubmit} className="clean-modal-body">
          <div className="clean-callout neutral">
            <strong>Privacy Note:</strong> Please do not include names, phone numbers or other personal information. No personal data or IP addresses are collected or stored.
          </div>

          <label className="left-section">
            <span className="left-section-title">Overall usefulness (1 = poor, 5 = clear)</span>
            <select
              className="clean-search-input"
              value={rating}
              onChange={(e) => setRating(Number(e.target.value))}
              aria-label="Rating from 1 to 5"
            >
              {[5, 4, 3, 2, 1].map((n) => (
                <option key={n} value={n}>{n} / 5</option>
              ))}
            </select>
          </label>

          <label className="left-section">
            <span className="left-section-title">Was this area actually affected? (optional)</span>
            <select
              className="clean-search-input"
              value={actuallyAffected}
              onChange={(e) => setActuallyAffected(e.target.value)}
              aria-label="Was this area actually affected"
            >
              <option value="unsure">Unsure / Just browsing</option>
              <option value="yes">Yes — flooding or landslide observed</option>
              <option value="no">No — area remained unaffected</option>
            </select>
          </label>

          <label className="left-section">
            <span className="left-section-title">Short comment (optional)</span>
            <textarea
              className="clean-search-input"
              style={{ width: "100%", minHeight: "76px" }}
              maxLength={500}
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder="What was helpful or confusing?"
            />
          </label>

          {status === "saved" && <p className="popover-status-msg">Thank you — anonymous feedback saved.</p>}
          {status === "error" && <p className="muted-caption">Could not reach backend right now; please try again when online.</p>}
          {status !== "idle" && status !== "saving" && status !== "saved" && status !== "error" && (
            <p className="muted-caption" role="alert">{status}</p>
          )}

          <div className="clean-modal-footer" style={{ gap: "8px" }}>
            <button type="button" className="clean-btn-secondary" onClick={onClose}>Close</button>
            <button type="submit" className="clean-btn-primary" disabled={status === "saving"}>
              {status === "saving" ? "Saving..." : "Submit Feedback"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

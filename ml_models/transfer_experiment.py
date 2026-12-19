#!/usr/bin/env python3
"""District transfer experiment (Nilgiris -> Wayanad) when verified labels exist for both."""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "ml_models"))
from validate_labels import LABELS_DIR, load_label_files  # noqa: E402


def run_transfer_report(
    labels_dir: Path = LABELS_DIR,
    out_path: Path = REPO_ROOT / "docs" / "TRANSFER_REPORT.md",
    source_district: str = "Nilgiris",
    target_district: str = "Wayanad",
) -> dict:
    errors, non_ex = load_label_files(labels_dir)
    if errors or len(non_ex) == 0:
        n_src, n_tgt = 0, 0
    else:
        yes_df = non_ex[non_ex["verified"].astype(str).str.lower() == "yes"]
        dist_col = yes_df.get("district", pd.Series(dtype=str)).astype(str).str.lower()
        n_src = int((dist_col == source_district.lower()).sum())
        n_tgt = int((dist_col == target_district.lower()).sum())

    status = "insufficient_target_labels" if n_tgt < 5 else "evaluated"
    note = (
        f"no labels for the target district ({target_district}) yet "
        f"(verified target positives = {n_tgt}; minimum 5 required)."
        if n_tgt == 0
        else f"insufficient target positives ({n_tgt} < 5) for statistical transfer evaluation."
    )

    lines = [
        f"# Cross-District Transfer Experiment ({source_district} → {target_district})",
        "",
        f"- **Generated:** `{datetime.now(timezone.utc).isoformat()}`",
        f"- **Source District ({source_district}) verified positives (`ml_models/labels/`):** `{n_src}`",
        f"- **Target District ({target_district}) verified positives (`ml_models/labels/`):** `{n_tgt}`",
        f"- **Status:** `{status}` — {note}",
        "",
        "## Planned Protocol",
        f"1. Train XGBoost on verified `{source_district}` labels (`is_example=false`, `verified=yes`).",
        (
            f"2. Evaluate zero-shot on held-out `{target_district}` labels with 1000x bootstrap 95% CIs "
            "(`F1`, `ROC-AUC`, `PR-AUC`, `Brier`)."
        ),
        "",
    ]
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return {"status": status, "n_source": n_src, "n_target": n_tgt, "out_path": str(out_path)}


if __name__ == "__main__":
    print(run_transfer_report())

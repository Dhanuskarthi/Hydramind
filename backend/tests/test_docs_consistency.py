"""
Documentation consistency tests (Phase 2).

Fails if stale 0.35 / 0.65 (or 35% / 65%) ensemble weights appear next to
LSTM / XGBoost in README.md or docs/*.md unless explicitly labelled "design prior"
(or inside the validation sweep table in docs/metrics.md).
"""
from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
WEIGHT_PATTERN = re.compile(r"(0\.35|0\.65|35%|65%)")
MODEL_PATTERN = re.compile(r"(lstm|xgboost|xgb)", re.IGNORECASE)


def test_no_stale_ensemble_weights_in_docs():
    doc_files = [REPO_ROOT / "README.md"] + sorted((REPO_ROOT / "docs").glob("*.md"))
    violations: list[str] = []

    for doc in doc_files:
        for lineno, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), start=1):
            # Allow the validation sweep table row in docs/metrics.md
            if doc.name == "metrics.md" and line.strip().startswith("| 0.35 | 0.65 |"):
                continue
            if "design prior" in line.lower():
                continue
            if WEIGHT_PATTERN.search(line) and MODEL_PATTERN.search(line):
                violations.append(f"{doc.relative_to(REPO_ROOT)}:{lineno}: {line.strip()}")

    assert not violations, "Stale 0.35/0.65 ensemble weights found in docs:\n" + "\n".join(violations)

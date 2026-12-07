"""
Documentation consistency tests (Phase 2 & Phase 4).

1. Fails if stale 0.35 / 0.65 (or 35% / 65%) ensemble weights appear next to
   LSTM / XGBoost in README.md or docs/*.md unless explicitly labelled "design prior"
   (or inside the validation sweep table in docs/metrics.md).
2. Programmatically checks that key numbers in docs/metrics.md match README.md,
   docs/mini_project_report.md, and docs/presentation_and_demo.md.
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
            if doc.name == "metrics.md" and line.strip().startswith("| 0.35 | 0.65 |"):
                continue
            if "design prior" in line.lower():
                continue
            if WEIGHT_PATTERN.search(line) and MODEL_PATTERN.search(line):
                violations.append(f"{doc.relative_to(REPO_ROOT)}:{lineno}: {line.strip()}")

    assert not violations, "Stale 0.35/0.65 ensemble weights found in docs:\n" + "\n".join(violations)


def test_metrics_md_numbers_match_submission_docs():
    metrics_text = (REPO_ROOT / "docs" / "metrics.md").read_text(encoding="utf-8")
    readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    report_text = (REPO_ROOT / "docs" / "mini_project_report.md").read_text(encoding="utf-8")
    slides_text = (REPO_ROOT / "docs" / "presentation_and_demo.md").read_text(encoding="utf-8")

    # Extract key measured values from docs/metrics.md
    xgb_spatial = re.search(
        r"\| XGBoost \(12 features\) \| [^|]+ \| [^|]+ \| (\d+\.\d+) \[[^\]]+\] \| (\d+\.\d+)",
        metrics_text,
    )
    assert xgb_spatial is not None, "Could not parse XGBoost spatial row in docs/metrics.md"
    xgb_f1, xgb_auc = xgb_spatial.group(1), xgb_spatial.group(2)

    temporal_section = metrics_text.split("## 2. Temporal")[1]
    logreg_test = re.search(
        r"\| Logistic Regression \(rain \+ soil\) \| [^|]+ \| [^|]+ \| (\d+\.\d+)",
        temporal_section,
    )
    assert logreg_test is not None, "Could not parse LogReg test row in docs/metrics.md"
    logreg_f1 = logreg_test.group(1)

    lstm_test = re.search(r"\| LSTM Only \(7-day sequence\) \| [^|]+ \| [^|]+ \| (\d+\.\d+)", temporal_section)
    assert lstm_test is not None, "Could not parse LSTM test row in docs/metrics.md"
    lstm_f1 = lstm_test.group(1)

    real_xgb = re.search(
        r"\| XGBoost \(rain \+ soil \+ elev\) \| [^|]+ \| [^|]+ \| [^|]+ \| (\d+\.\d+)",
        metrics_text.split("## 3. Real vs Synthetic")[1],
    )
    assert real_xgb is not None, "Could not parse Real XGBoost row in docs/metrics.md"
    real_xgb_auc = real_xgb.group(1)

    for doc_name, text in [
        ("README.md", readme_text),
        ("docs/mini_project_report.md", report_text),
        ("docs/presentation_and_demo.md", slides_text),
    ]:
        for val in (xgb_f1, xgb_auc, logreg_f1, lstm_f1, real_xgb_auc, "15.34 mm"):
            assert val in text, f"Expected metric {val} from docs/metrics.md to appear in {doc_name}"


def test_metrics_section_provenance_tags():
    metrics_text = (REPO_ROOT / "docs" / "metrics.md").read_text(encoding="utf-8")
    sec1 = metrics_text.split("## 1. Spatial")[1].split("## 2. Temporal")[0]
    sec2 = metrics_text.split("## 2. Temporal")[1].split("## 3. Real")[0]
    sec3 = metrics_text.split("## 3. Real")[1].split("## 4. Measured")[0]

    assert "SYNTHETIC (rule-derived proxy)" in sec1
    assert "REAL CITABLE EVENTS" not in sec1
    assert "SYNTHETIC (rule-derived proxy)" in sec2
    assert "REAL CITABLE EVENTS" not in sec2
    assert "REAL (Open-Meteo + events_real.csv, n real positives =" in sec3


def test_weights_file_provenance_and_docs_api_parity():
    import json

    from app.config import settings

    weights_path = REPO_ROOT / "backend" / "models" / "ensemble_weights.json"
    data = json.loads(weights_path.read_text(encoding="utf-8"))
    prod = data["production_weights"]
    cand = data["real_data_weights_candidate"]

    assert "synthetic" in prod["selected_on"].lower()
    assert "SYNTHETIC" in prod["label_provenance"]
    assert prod["weights_source"] == settings.ENSEMBLE_WEIGHTS_SOURCE
    assert cand["informational_only"] is True

    readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert settings.ENSEMBLE_WEIGHTS_SOURCE in readme_text

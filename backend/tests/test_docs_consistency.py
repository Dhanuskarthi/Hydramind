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

    real_sec = metrics_text.split("## 3. Real vs Synthetic")[1]
    assert "insufficient positives" in real_sec
    assert "6848" in real_sec and "6624" in real_sec
    assert "In-sample (train years 2018-2022): memorisation check, NOT validation" in real_sec
    assert "Out-of-sample (2023-2025)" in real_sec
    assert "Data Limitations" in real_sec
    oos_m = re.search(
        r"\| 2023-11-23 \| Coonoor \| (\d+\.\d+ mm) \| [^|]+ \| [^|]+ \| [^|]+ \| (\d+\.\d+%) \|",
        real_sec,
    )
    assert oos_m is not None, "Could not parse Out-of-sample 2023-11-23 row in docs/metrics.md"
    oos_rain, oos_pct = oos_m.group(1), oos_m.group(2)

    viva_text = (REPO_ROOT / "docs" / "viva_qa.md").read_text(encoding="utf-8")
    checklist_text = (REPO_ROOT / "docs" / "SUBMISSION_CHECKLIST.md").read_text(encoding="utf-8")
    for doc_name, text in [
        ("docs/metrics.md", metrics_text),
        ("README.md", readme_text),
        ("docs/mini_project_report.md", report_text),
        ("docs/presentation_and_demo.md", slides_text),
        ("docs/viva_qa.md", viva_text),
        ("docs/SUBMISSION_CHECKLIST.md", checklist_text),
    ]:
        assert "0.662" not in text, f"Stale mixed aggregate 0.662 found in {doc_name}"
        assert "13.60 mm" not in text, f"Stale mixed aggregate 13.60 mm found in {doc_name}"

    for doc_name, text in [
        ("README.md", readme_text),
        ("docs/mini_project_report.md", report_text),
        ("docs/presentation_and_demo.md", slides_text),
    ]:
        for val in (xgb_f1, xgb_auc, logreg_f1, lstm_f1, oos_rain, oos_pct, "insufficient positives", "6,624"):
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


def _all_active_doc_files():
    files = [REPO_ROOT / "README.md"]
    for p in (REPO_ROOT / "docs").rglob("*.md"):
        if "audit" in p.parts:
            continue
        files.append(p)
    return files


def test_no_deleted_jsx_component_references():
    src_root = REPO_ROOT / "frontend" / "src"
    existing_jsx = {p.name for p in src_root.rglob("*.jsx")}
    for doc in _all_active_doc_files():
        text = doc.read_text(encoding="utf-8")
        for ref in re.findall(r"\b([A-Za-z0-9_]+\.jsx)\b", text):
            assert ref in existing_jsx, f"Deleted or missing component '{ref}' referenced in {doc.name}"


def test_no_eoc_or_command_center_in_docs():
    for doc in _all_active_doc_files():
        text = doc.read_text(encoding="utf-8")
        assert not re.search(r"\bEOC\b", text), f"Stale 'EOC' UI label found in {doc.name}"
        assert "Command Center" not in text, f"Stale 'Command Center' label found in {doc.name}"


def test_real_positives_count_matches_metrics_md():
    metrics_text = (REPO_ROOT / "docs" / "metrics.md").read_text(encoding="utf-8")
    m = re.search(r"n real positives = (\d+)", metrics_text)
    assert m is not None, "Missing 'n real positives = N' in docs/metrics.md"
    n_pos = m.group(1)

    for rel in [
        "README.md",
        "docs/mini_project_report.md",
        "docs/presentation_and_demo.md",
        "docs/viva_qa.md",
        "docs/SUBMISSION_CHECKLIST.md",
    ]:
        text = (REPO_ROOT / rel).read_text(encoding="utf-8")
        has_count = (
            re.search(rf"(`{n_pos}`|\b{n_pos}\b)[^.\n]{{0,25}}verified", text)
            or f"n real positives = {n_pos}" in text
        )
        assert has_count, f"Expected verified real-positive count ({n_pos}) from docs/metrics.md in {rel}"
        assert "3 verified" not in text, f"Stale '3 verified' count found in {rel}"


def test_submission_checklist_matches_test_counts_json():
    import json

    counts_path = REPO_ROOT / "docs" / "test_counts.json"
    assert counts_path.exists(), "docs/test_counts.json missing; run scripts/update_test_counts.py"
    counts = json.loads(counts_path.read_text(encoding="utf-8"))
    checklist = (REPO_ROOT / "docs" / "SUBMISSION_CHECKLIST.md").read_text(encoding="utf-8")

    b = counts["backend"]
    f = counts["frontend"]
    assert str(b["passed"]) in checklist, f"Backend count {b['passed']} missing from docs/SUBMISSION_CHECKLIST.md"
    assert str(b["passed_without_tf"]) in checklist, (
        f"Backend CI count {b['passed_without_tf']} missing from docs/SUBMISSION_CHECKLIST.md"
    )
    assert str(f["passed"]) in checklist, f"Frontend count {f['passed']} missing from docs/SUBMISSION_CHECKLIST.md"


def test_model_cards_and_feature_flags_consistent():
    metrics_text = (REPO_ROOT / "docs" / "metrics.md").read_text(encoding="utf-8")
    m = re.search(r"n real positives = (\d+)", metrics_text)
    assert m is not None
    n_pos = m.group(1)

    xgb_card = (REPO_ROOT / "docs" / "MODEL_CARD_xgboost.md").read_text(encoding="utf-8")
    lstm_card = (REPO_ROOT / "docs" / "MODEL_CARD_lstm.md").read_text(encoding="utf-8")
    assert "w_xgb = 1.00" in xgb_card
    assert f"`{n_pos}` verified" in xgb_card
    assert "w_lstm = 0.00" in lstm_card
    assert f"`{n_pos}` verified" in lstm_card

    readme_text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    for flag in (
        "ENABLE_ALERT_DISPATCH",
        "REQUIRE_TWO_PERSON_APPROVAL",
        "STACKING_ENABLED",
        "UNET_ENABLED",
        "UNCERTAINTY_ENABLED",
    ):
        assert flag in readme_text, f"Feature flag {flag} missing from README.md"


def test_thresholds_conformal_and_transfer_docs_parity():
    import json

    th = json.loads((REPO_ROOT / "backend" / "models" / "risk_thresholds.json").read_text(encoding="utf-8"))
    assert th["tuned"] is False
    assert th["n_positives"] < 20

    conf = json.loads((REPO_ROOT / "backend" / "models" / "conformal.json").read_text(encoding="utf-8"))
    assert conf["n_calibration"] >= 50
    assert "synthetic" in conf["label_provenance"].lower()

    ver_text = (REPO_ROOT / "docs" / "FINAL_VERIFICATION_v1.3.md").read_text(encoding="utf-8")
    assert "conformal.json" in ver_text

    transfer_text = (REPO_ROOT / "docs" / "TRANSFER_REPORT.md").read_text(encoding="utf-8")
    assert "insufficient_target_labels" in transfer_text

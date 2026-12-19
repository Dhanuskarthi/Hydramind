#!/usr/bin/env python3
"""Fail CI if any feature flag default in backend/app/config.py drifts from docs/FINAL_VERIFICATION_v1.3.md."""
from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = REPO_ROOT / "backend" / "app" / "config.py"
VERIFICATION_DOC = REPO_ROOT / "docs" / "FINAL_VERIFICATION_v1.3.md"

TRACKED_FLAGS = [
    "ENABLE_ALERT_DISPATCH",
    "REQUIRE_TWO_PERSON_APPROVAL",
    "STACKING_ENABLED",
    "UNET_ENABLED",
    "UNCERTAINTY_ENABLED",
    "ENABLE_BACKGROUND_REFRESH",
]


def check_flag_parity(
    config_path: Path = CONFIG_PATH,
    doc_path: Path = VERIFICATION_DOC,
) -> list[str]:
    config_text = config_path.read_text(encoding="utf-8")
    doc_text = doc_path.read_text(encoding="utf-8")
    errors: list[str] = []

    for flag in TRACKED_FLAGS:
        m = re.search(rf'{flag}:\s*bool\s*=\s*os\.getenv\("{flag}",\s*"(true|false)"\)', config_text)
        if not m:
            errors.append(f"{flag}: default not found in {config_path.name}")
            continue
        default_val = m.group(1)
        expected_row = re.search(rf"\|\s*`{flag}`\s*\|\s*`{default_val}`\s*\|", doc_text)
        if not expected_row:
            errors.append(
                f"{flag}: config default `{default_val}` does not match {doc_path.name}"
            )
    return errors


if __name__ == "__main__":
    errs = check_flag_parity()
    if errs:
        for e in errs:
            print(f"FLAG PARITY ERROR: {e}", file=sys.stderr)
        raise SystemExit(1)
    print(f"Feature flag parity OK ({len(TRACKED_FLAGS)} flags verified).")

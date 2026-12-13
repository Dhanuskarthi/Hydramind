#!/usr/bin/env python3
"""Run backend pytest and frontend node --test and record counts to docs/test_counts.json."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
FRONTEND_DIR = REPO_ROOT / "frontend"
OUT_PATH = REPO_ROOT / "docs" / "test_counts.json"


def run_backend_pytest() -> tuple[int, int]:
    env = os.environ.copy()
    env.setdefault("KERAS_HOME", str(Path(tempfile.gettempdir()) / "hydramind_keras"))
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    out = proc.stdout + "\n" + proc.stderr
    m_pass = re.search(r"(\d+)\s+passed", out)
    m_skip = re.search(r"(\d+)\s+skipped", out)
    passed = int(m_pass.group(1)) if m_pass else 0
    skipped = int(m_skip.group(1)) if m_skip else 0
    return passed, skipped


def run_frontend_tests() -> tuple[int, int]:
    cmd = (
        ["cmd", "/c", "node --test tests/*.test.mjs"]
        if os.name == "nt"
        else ["sh", "-c", "node --test tests/*.test.mjs"]
    )
    proc = subprocess.run(
        cmd,
        cwd=FRONTEND_DIR,
        capture_output=True,
        text=True,
        check=True,
    )
    out = proc.stdout + "\n" + proc.stderr
    m_pass = re.search(r"pass\s+(\d+)", out)
    m_fail = re.search(r"fail\s+(\d+)", out)
    passed = int(m_pass.group(1)) if m_pass else 0
    failed = int(m_fail.group(1)) if m_fail else 0
    return passed, failed


def main() -> None:
    b_passed, b_skipped = run_backend_pytest()
    f_passed, f_failed = run_frontend_tests()
    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "backend": {
            "passed": b_passed,
            "skipped": b_skipped,
            "passed_without_tf": b_passed - 1 if b_skipped == 0 else b_passed,
            "skipped_without_tf": 1,
        },
        "frontend": {
            "passed": f_passed,
            "failed": f_failed,
        },
    }
    OUT_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {OUT_PATH}: {json.dumps(payload)}")


if __name__ == "__main__":
    main()

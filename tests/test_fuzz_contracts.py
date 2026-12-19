"""Regression for the bounded deterministic output-parser fuzz campaign."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_parser_fuzz_cli_finishes_with_zero_unexpected_exceptions(tmp_path: Path) -> None:
    output = tmp_path / "fuzz.json"
    result = subprocess.run(
        [sys.executable, "scripts/fuzz_output_parsers.py", "--cases", "200", "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(output.read_text())
    assert payload["parser_cases"] == 200 and payload["seed"] == 20261219
    assert payload["unexpected_exception_count"] == 0
    assert sum(payload["judge"][key] for key in ("accepted", "typed_rejections")) == 200
    assert sum(payload["generator"][key] for key in ("accepted", "typed_rejections")) == 200
    assert "Only accepted payloads or typed output errors are allowed" in payload["contract"]

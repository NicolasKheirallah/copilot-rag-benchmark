"""Coverage-guided parser fuzz loop: real line feedback, typed errors, determinism."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load():
    spec = importlib.util.spec_from_file_location("guided_fuzz_script", ROOT / "scripts/coverage_guided_fuzz.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_coverage_guided_fuzz_campaign_adds_lines_and_is_deterministic() -> None:
    module = _load()
    first = module.run_guided(400, 20261219)
    second = module.run_guided(400, 20261219)
    first.pop("elapsed_seconds")
    second.pop("elapsed_seconds")
    assert first == second
    assert first["cases_executed"] == 400
    assert first["final_covered_lines"] > first["baseline_covered_lines"]
    assert first["new_covered_lines"] >= 1 and first["iterations_with_new_lines"] >= 1
    assert first["corpus_size"] >= 9
    assert first["unexpected_exception_count"] == 0
    assert first["judge_accepted"] + first["judge_typed_rejections"] == 400
    assert first["generator_accepted"] + first["generator_typed_rejections"] == 400
    assert "line coverage" in first["feedback"]

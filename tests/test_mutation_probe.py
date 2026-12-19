"""Deterministic mutant generation and safe application for the metric mutation probe."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _script():
    spec = importlib.util.spec_from_file_location("mutation_probe_script", ROOT / "scripts/mutation_probe.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_mutation_probe_generates_unique_compilable_operator_mutants() -> None:
    module = _script()
    source = "def f(a, b):\n    return a + b if a <= b and b > 0 else a - b\n"
    mutants = module.collect_mutants(source)
    ids = [mutant.id for mutant in mutants]
    assert len(ids) == len(set(ids)) and len(mutants) >= 4
    rules = {mutant.rule for mutant in mutants}
    assert {"Add->-", "LtE-><", "Gt->>=", "Sub->+"} <= rules
    mutated = module.apply_mutant(source, mutants[0])
    assert mutated != source
    compile(mutated, "mutant", "exec")
    assert module.collect_mutants("def f(a):\n    return a + 1 if a > 0 else a\n")
    assert module.collect_mutants("def f(a):\n    return a\n") == []


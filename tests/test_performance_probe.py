"""Concurrency-aware synthetic local scale probe checks."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

PROBE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "performance_probe.py"


def _load_probe() -> ModuleType:
    spec = importlib.util.spec_from_file_location("performance_probe_for_test", PROBE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_probe_reports_configured_concurrency_and_derived_throughput() -> None:
    probe = _load_probe()
    report = probe.run_probe(
        copies=1,
        trials=1,
        warmup=0,
        providers=("local-bm25",),
        k=3,
        concurrency=4,
    )
    assert report["probe"] == "synthetic-local-scale-v2"
    workload = report["workload"]
    assert workload["concurrency"] == 4
    pairs = workload["pairs_per_run"]
    timing = report["run_benchmark_seconds"]["trials"][0]
    throughput = report["run_benchmark_pairs_per_second"]
    assert throughput["trials"] == [round(pairs / timing, 4)]
    assert throughput["median"] == throughput["trials"][0]
    assert throughput["min"] <= throughput["median"] <= throughput["max"]
    assert "wall-clock" in throughput["definition"] and "local engineering measurement only" in throughput["definition"]
    assert report["all_trial_statuses"] == ["completed"]


def test_probe_cli_rejects_out_of_range_concurrency(monkeypatch: pytest.MonkeyPatch) -> None:
    probe = _load_probe()
    monkeypatch.setattr(sys, "argv", ["performance_probe.py", "--concurrency", "33"])
    with pytest.raises(SystemExit) as raised:
        probe.main()
    assert raised.value.code == 2

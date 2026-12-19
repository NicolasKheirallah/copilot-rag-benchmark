"""Bounded SQLite soak wrapper invariants and aggregation over repeated probes."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load():
    spec = importlib.util.spec_from_file_location("soak_probe_script", ROOT / "scripts/sqlite_soak_probe.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _report(**changes):
    value = {
        "observed_probe_runs": 10, "completed_probe_runs": 10,
        "counts": {"expected_writer_runs": 10, "writer_runs": 10, "reader_snapshots": 12},
        "writer_run_sequence": {"n": 10, "p95_ms": 2.0},
        "reader_snapshot": {"n": 12, "p95_ms": 3.0},
        "integrity_ok": True, "schema_version": 5, "journal_mode": "wal",
        "large_payload": {"roundtrip_exact": True},
        "many_provider": {"expected_items": 4, "observed_items": 4},
        "errors": [], "alive_threads": [],
    }
    value.update(changes)
    return value


def test_soak_aggregates_cycles_and_reports_invariant_failures() -> None:
    module = _load()
    calls = []

    def fake_probe(**options):
        calls.append(options)
        return _report()

    passed = module.run_soak(cycles=2, probe=fake_probe, probe_options={"writers": 3})
    assert passed["passed"] is True and passed["cycles_completed"] == 2
    assert passed["total_writer_runs"] == 20 and passed["total_reader_snapshots"] == 24
    assert passed["total_completed_probe_runs"] == 20 and passed["failures"] == []
    assert calls == [{"writers": 3}, {"writers": 3}]
    failed = module.run_soak(
        cycles=1,
        probe=lambda **_: _report(
            errors=["busy"], counts={"expected_writer_runs": 10, "writer_runs": 9},
            large_payload={"roundtrip_exact": False},
            many_provider={"expected_items": 4, "observed_items": 3},
        ),
    )
    assert failed["passed"] is False and len(failed["failures"]) >= 4
    assert any("errors" in item for item in failed["failures"])
    assert any("large payload" in item for item in failed["failures"])

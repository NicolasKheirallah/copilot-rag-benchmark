"""Bounded SQLite contention probe contract checks."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

PROBE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "sqlite_contention_probe.py"


def _load_probe() -> ModuleType:
    spec = importlib.util.spec_from_file_location("sqlite_contention_probe_for_test", PROBE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_probe_reports_clean_writer_reader_large_payload_and_many_provider_checks() -> None:
    report = _load_probe().run_probe(
        writers=2, readers=2, writes_per_writer=2, large_payload_kib=16,
        provider_count=3, items_per_provider=4,
    )
    assert report["probe"] == "sqlite-contention-bounded-v1"
    assert report["errors"] == [] and report["alive_threads"] == []
    assert report["counts"]["expected_writer_runs"] == 4
    assert report["counts"]["writer_runs"] == 4 and report["counts"]["reader_snapshots"] > 0
    assert report["observed_probe_runs"] == 4 and report["completed_probe_runs"] == 4
    assert report["large_payload"]["roundtrip_exact"] is True
    assert report["many_provider"]["observed_items"] == report["many_provider"]["expected_items"] == 12
    assert report["integrity_ok"] is True and report["journal_mode"] == "wal"
    assert report["online_snapshot_claim"] is False and report["sla_or_soak_claim"] is False


def test_probe_rejects_out_of_range_writer_count() -> None:
    probe = _load_probe()
    try:
        probe.run_probe(writers=0)
    except ValueError as exc:
        assert "writers/readers" in str(exc)
    else:
        raise AssertionError("writers=0 should be rejected")

#!/usr/bin/env python3
"""Repeat the bounded SQLite contention probe over a time window for local soak evidence."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sqlite_contention_probe import run_probe  # noqa: E402


def run_soak(
    *,
    cycles: int = 4,
    duration_seconds: float = 0.0,
    probe: Callable[..., dict[str, Any]] = run_probe,
    probe_options: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run complete independent probe cycles until both cycle and time goals are reached."""

    if cycles < 1:
        raise ValueError("cycles must be positive")
    if duration_seconds < 0:
        raise ValueError("duration_seconds must be nonnegative")
    started = time.monotonic()
    reports: list[dict[str, Any]] = []
    failures: list[str] = []
    cycle = 0
    while cycle < cycles or (duration_seconds > 0 and time.monotonic() - started < duration_seconds):
        cycle += 1
        begin = time.monotonic()
        report = probe(**(probe_options or {}))
        elapsed = round(time.monotonic() - begin, 4)
        reports.append({
            "cycle": cycle,
            "elapsed_seconds": elapsed,
            "observed_probe_runs": report.get("observed_probe_runs"),
            "completed_probe_runs": report.get("completed_probe_runs"),
            "expected_writer_runs": (report.get("counts") or {}).get("expected_writer_runs"),
            "writer_runs": (report.get("counts") or {}).get("writer_runs"),
            "reader_snapshots": (report.get("counts") or {}).get("reader_snapshots"),
            "writer_latency": report.get("writer_run_sequence"),
            "reader_latency": report.get("reader_snapshot"),
            "integrity_ok": report.get("integrity_ok"),
            "schema_version": report.get("schema_version"),
            "journal_mode": report.get("journal_mode"),
            "large_payload": report.get("large_payload"),
            "many_provider": report.get("many_provider"),
            "errors": report.get("errors") or [],
            "alive_threads": report.get("alive_threads") or [],
        })
        counts = report.get("counts") or {}
        if report.get("errors"):
            failures.append(f"cycle {cycle}: worker errors: {report['errors']}")
        if report.get("alive_threads"):
            failures.append(f"cycle {cycle}: live threads: {report['alive_threads']}")
        if report.get("integrity_ok") is not True:
            failures.append(f"cycle {cycle}: integrity report not ok")
        if counts.get("writer_runs") != counts.get("expected_writer_runs"):
            failures.append(f"cycle {cycle}: writer count mismatch")
        if report.get("observed_probe_runs") != report.get("completed_probe_runs"):
            failures.append(f"cycle {cycle}: incomplete probe runs")
        if (report.get("large_payload") or {}).get("roundtrip_exact") is not True:
            failures.append(f"cycle {cycle}: large payload roundtrip mismatch")
        many = report.get("many_provider") or {}
        if many.get("observed_items") != many.get("expected_items"):
            failures.append(f"cycle {cycle}: many-provider item mismatch")
        if duration_seconds > 0 and cycle >= max(cycles, 1000):
            break  # hard guard; cycles is a minimum when a duration is requested
    elapsed_total = round(time.monotonic() - started, 3)
    return {
        "schema": "crab-sqlite-soak-probe-v1",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "requested_cycles": cycles,
        "requested_duration_seconds": duration_seconds,
        "cycles_completed": len(reports),
        "elapsed_seconds": elapsed_total,
        "passed": not failures,
        "failures": failures,
        "total_observed_probe_runs": sum(item["observed_probe_runs"] or 0 for item in reports),
        "total_completed_probe_runs": sum(item["completed_probe_runs"] or 0 for item in reports),
        "total_writer_runs": sum(item["writer_runs"] or 0 for item in reports),
        "total_reader_snapshots": sum(item["reader_snapshots"] or 0 for item in reports),
        "cycles": reports,
        "scope": (
            "Repeated complete local probes in independent temporary workspaces on one host. "
            "Provides bounded sustained-contention soak evidence, not production-scale SLA, "
            "cross-host, power-loss durability or crash-recovery qualification."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cycles", type=int, default=4)
    parser.add_argument("--duration-seconds", type=float, default=0.0)
    parser.add_argument("--writers", type=int, default=8)
    parser.add_argument("--readers", type=int, default=6)
    parser.add_argument("--writes-per-writer", type=int, default=100)
    parser.add_argument("--provider-count", type=int, default=32)
    parser.add_argument("--items-per-provider", type=int, default=50)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run_soak(
        cycles=args.cycles, duration_seconds=args.duration_seconds,
        probe_options={
            "writers": args.writers, "readers": args.readers,
            "writes_per_writer": args.writes_per_writer,
            "provider_count": args.provider_count, "items_per_provider": args.items_per_provider,
        },
    )
    text = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(json.dumps({
        key: report[key] for key in (
            "passed", "cycles_completed", "elapsed_seconds", "total_writer_runs",
            "total_reader_snapshots", "total_completed_probe_runs", "failures",
        )
    }))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

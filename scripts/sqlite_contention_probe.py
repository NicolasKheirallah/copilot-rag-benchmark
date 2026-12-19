#!/usr/bin/env python3
"""Bounded local SQLite contention probe (engineering evidence, not an SLA)."""

from __future__ import annotations

import argparse
import json
import platform
import statistics
import tempfile
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from copilot_rag_benchmark import __version__
from copilot_rag_benchmark.models import RunConfig
from copilot_rag_benchmark.providers import default_provider_config
from copilot_rag_benchmark.runner import environment_snapshot
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.workspace import Workspace


def _percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((len(ordered) - 1) * fraction)))
    return round(ordered[index], 4)


def _summary(values: list[float]) -> dict[str, Any]:
    return {
        "n": len(values),
        "median_ms": round(statistics.median(values), 4) if values else None,
        "p95_ms": _percentile(values, 0.95),
        "max_ms": round(max(values), 4) if values else None,
    }


def _config(*, name: str, providers: list[Any]) -> RunConfig:
    return RunConfig(
        name=name,
        dataset_id="synthetic-enterprise",
        dataset_version="1.0.0",
        dataset_sha256="0" * 64,
        providers=providers,
        k=5,
        bootstrap_samples=0,
    )


def run_probe(
    *,
    writers: int = 6,
    readers: int = 4,
    writes_per_writer: int = 8,
    large_payload_kib: int = 1024,
    provider_count: int = 16,
    items_per_provider: int = 27,
) -> dict[str, Any]:
    if writers < 1 or writers > 16 or readers < 1 or readers > 16:
        raise ValueError("writers/readers must be between 1 and 16")
    if writes_per_writer < 1 or writes_per_writer > 100:
        raise ValueError("writes_per_writer must be between 1 and 100")
    if large_payload_kib < 1 or large_payload_kib > 8192:
        raise ValueError("large_payload_kib must be between 1 and 8192")
    if provider_count < 1 or provider_count > 64 or items_per_provider < 1 or items_per_provider > 1000:
        raise ValueError("provider_count must be 1..64 and items_per_provider 1..1000")
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="crab-contention-probe-") as temp_dir:
        workspace = Workspace(Path(temp_dir) / "workspace")
        workspace.initialize()
        template = default_provider_config("local-bm25")
        base_config = _config(name="Contention probe", providers=[template])
        environment = environment_snapshot(20261219)
        writer_stores = [RunStore(workspace) for _ in range(writers)]
        reader_stores = [RunStore(workspace) for _ in range(readers)]
        barrier = threading.Barrier(writers + readers)
        readers_ready = threading.Event()
        reader_first_count = [0]
        writer_latencies: list[float] = []
        reader_latencies: list[float] = []
        errors: list[str] = []
        counters = {"writer_runs": 0, "reader_snapshots": 0}
        counter_lock = threading.Lock()
        pending_writers = [writers]
        writers_done = threading.Event()

        def writer_worker(index: int, store: RunStore) -> None:
            local_latencies: list[float] = []
            try:
                barrier.wait(timeout=30)
                if not readers_ready.wait(timeout=30):
                    raise TimeoutError("readers did not complete a snapshot before writers began")
                for attempt in range(writes_per_writer):
                    run_id = f"probe-{index:02d}-{attempt:03d}"
                    begin = time.perf_counter()
                    store.create_run(run_id, base_config, environment, pairs=[])
                    store.set_run_status(run_id, "running")
                    store.set_run_status(run_id, "completed")
                    local_latencies.append((time.perf_counter() - begin) * 1000.0)
                    with counter_lock:
                        counters["writer_runs"] += 1
                writer_latencies.extend(local_latencies)
            except Exception as exc:  # record contention failures rather than hiding them
                errors.append(f"writer {index}: {type(exc).__name__}: {exc}")
            finally:
                try:
                    store.close()
                finally:
                    with counter_lock:
                        pending_writers[0] -= 1
                        if pending_writers[0] == 0:
                            writers_done.set()

        def reader_worker(index: int, store: RunStore) -> None:
            local_latencies: list[float] = []
            first = True
            try:
                barrier.wait(timeout=30)
                while True:
                    begin = time.perf_counter()
                    store.list_runs()
                    store.summary_counts()
                    local_latencies.append((time.perf_counter() - begin) * 1000.0)
                    with counter_lock:
                        counters["reader_snapshots"] += 1
                        if first:
                            reader_first_count[0] += 1
                            if reader_first_count[0] == readers:
                                readers_ready.set()
                    first = False
                    if writers_done.is_set():
                        break
                    time.sleep(0.001)
                reader_latencies.extend(local_latencies)
            except Exception as exc:
                errors.append(f"reader {index}: {type(exc).__name__}: {exc}")
            finally:
                store.close()

        writer_threads = [
            threading.Thread(target=writer_worker, args=(index, store), daemon=True)
            for index, store in enumerate(writer_stores)
        ]
        reader_threads = [
            threading.Thread(target=reader_worker, args=(index, store), daemon=True)
            for index, store in enumerate(reader_stores)
        ]
        for thread in [*writer_threads, *reader_threads]:
            thread.start()
        for thread in writer_threads:
            thread.join(timeout=120)
        writers_done.set()
        for thread in reader_threads:
            thread.join(timeout=120)
        alive = [thread.name for thread in [*writer_threads, *reader_threads] if thread.is_alive()]

        with RunStore(workspace) as checker:
            runs = checker.list_runs()
            probe_runs = [item for item in runs if str(item.get("id", "")).startswith("probe-")]
            completed = sum(1 for item in probe_runs if item.get("status") == "completed")
            # Large-result storage: one event payload write + read of the exact text.
            large_run_id = "probe-00-000"
            if completed:
                text = "x" * (large_payload_kib * 1024)
                begin = time.perf_counter()
                checker.add_event(large_run_id, "large_payload_probe", {"text": text})
                write_ms = (time.perf_counter() - begin) * 1000.0
                begin = time.perf_counter()
                events = checker.events(large_run_id)
                read_ms = (time.perf_counter() - begin) * 1000.0
                matched = any((event.get("payload") or {}).get("text") == text for event in events)
                large_payload: dict[str, Any] = {
                    "requested_kib": large_payload_kib,
                    "write_ms": round(write_ms, 4),
                    "read_ms": round(read_ms, 4),
                    "roundtrip_exact": matched,
                }
            else:
                large_payload = {"requested_kib": large_payload_kib, "roundtrip_exact": False}
            # Many-provider item storage through the public create_run path.
            many_providers = [
                template.model_copy(update={"id": f"local-bm25-{index:02d}"})
                for index in range(provider_count)
            ]
            pairs = [
                (f"query-{item:03d}", provider.id)
                for provider in many_providers
                for item in range(items_per_provider)
            ]
            many_config = _config(name="Many-provider contention probe", providers=many_providers)
            begin = time.perf_counter()
            checker.create_run("probe-many-provider", many_config, environment, pairs=pairs)
            many_create_ms = (time.perf_counter() - begin) * 1000.0
            begin = time.perf_counter()
            many_items = checker.items("probe-many-provider")
            many_items_read_ms = (time.perf_counter() - begin) * 1000.0
            expected_items = provider_count * items_per_provider
            many_provider = {
                "providers": provider_count,
                "items_per_provider": items_per_provider,
                "expected_items": expected_items,
                "observed_items": len(many_items),
                "create_ms": round(many_create_ms, 4),
                "items_read_ms": round(many_items_read_ms, 4),
            }
            integrity = workspace.integrity_report()
        elapsed = time.perf_counter() - started
    return {
        "probe": "sqlite-contention-bounded-v1",
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "application_version": __version__,
        "platform": platform.platform(),
        "parameters": {
            "writers": writers,
            "readers": readers,
            "writes_per_writer": writes_per_writer,
            "large_payload_kib": large_payload_kib,
            "provider_count": provider_count,
            "items_per_provider": items_per_provider,
        },
        "writer_run_sequence": _summary(writer_latencies),
        "reader_snapshot": _summary(reader_latencies),
        "counts": {**counters, "expected_writer_runs": writers * writes_per_writer},
        "observed_probe_runs": len(probe_runs),
        "completed_probe_runs": completed,
        "errors": errors,
        "alive_threads": alive,
        "large_payload": large_payload,
        "many_provider": many_provider,
        "integrity_ok": integrity.get("ok"),
        "schema_version": integrity.get("schema_version"),
        "journal_mode": integrity.get("journal_mode"),
        "elapsed_seconds": round(elapsed, 4),
        "online_snapshot_claim": False,
        "sla_or_soak_claim": False,
        "scope": "Bounded local threads with separate SQLite connections in one temp workspace; not a long-duration soak or cross-host SLA.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--writers", type=int, default=6)
    parser.add_argument("--readers", type=int, default=4)
    parser.add_argument("--writes-per-writer", type=int, default=8)
    parser.add_argument("--large-payload-kib", type=int, default=1024)
    parser.add_argument("--provider-count", type=int, default=16)
    parser.add_argument("--items-per-provider", type=int, default=27)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = run_probe(
        writers=args.writers, readers=args.readers, writes_per_writer=args.writes_per_writer,
        large_payload_kib=args.large_payload_kib, provider_count=args.provider_count,
        items_per_provider=args.items_per_provider,
    )
    text = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()

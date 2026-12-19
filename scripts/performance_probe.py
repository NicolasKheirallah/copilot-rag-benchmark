#!/usr/bin/env python3
"""Reproducible synthetic local scale probe.

This is an engineering measurement aid, not a quality or SLA claim. It clones
the deterministic synthetic corpus to grow document count while keeping the 27
synthetic queries and their judgments unchanged, saves the resulting bundle in
a temporary workspace, and times `run_benchmark` for local reference providers.
The original documents remain present; clones receive unique ids and are
tracked in metadata but have no additional qrels.

Use a temporary workspace only: the generated dataset is synthetic and the
timings are specific to this machine, Python runtime and provider selection.
"""

from __future__ import annotations

import argparse
import json
import platform
import resource
import statistics
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from copilot_rag_benchmark.datasets import DatasetStore, content_sha256
from copilot_rag_benchmark.models import DatasetBundle, RunConfig
from copilot_rag_benchmark.providers import default_provider_config
from copilot_rag_benchmark.runner import run_benchmark
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.synthetic import generate_synthetic_dataset
from copilot_rag_benchmark.workspace import Workspace

SOURCE_SEED = 1234
BENCHMARK_SEED = 20260717
LOCAL_PROVIDER_KEYS = ("local-bm25", "local-hybrid", "local-hybrid-rerank")


def _scaled_bundle(base: DatasetBundle, *, copies: int, source_seed: int) -> DatasetBundle:
    documents = list(base.documents)
    for copy_index in range(1, copies):
        for document in base.documents:
            documents.append(
                document.model_copy(
                    update={
                        "id": f"{document.id}__scale-{copy_index:03d}",
                        "metadata": {
                            **document.metadata,
                            "scale_probe_duplicate_of": document.id,
                        },
                    }
                )
            )
    manifest = base.manifest.model_copy(
        update={
            "id": "synthetic-scale-probe",
            "name": f"Synthetic scale probe ({copies}x corpus)",
            "description": (
                "Synthetic engineering scale probe: cloned corpus documents, unchanged queries/qrels; "
                "not enterprise evidence or a vendor quality claim."
            ),
            "metadata": {
                **base.manifest.metadata,
                "scale_probe": {
                    "source_dataset_id": base.manifest.id,
                    "source_dataset_version": base.manifest.version,
                    "source_seed": source_seed,
                    "corpus_copies": copies,
                },
            },
        }
    )
    return DatasetBundle(
        manifest=manifest,
        documents=documents,
        queries=base.queries,
        judgments=base.judgments,
    )


def _peak_rss_mib() -> float:
    """Return the process high-water RSS in MiB (resource units vary by OS)."""
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform == "darwin":
        return round(value / (1024 * 1024), 1)
    return round(value / 1024, 1)


def _parse_providers(raw: str) -> tuple[str, ...]:
    keys = tuple(part.strip() for part in raw.split(",") if part.strip())
    if not keys:
        raise argparse.ArgumentTypeError("--providers must name at least one local provider")
    unknown = [key for key in keys if key not in LOCAL_PROVIDER_KEYS]
    if unknown:
        raise argparse.ArgumentTypeError(
            f"unsupported probe provider(s): {', '.join(unknown)}; choose from {', '.join(LOCAL_PROVIDER_KEYS)}"
        )
    if len(set(keys)) != len(keys):
        raise argparse.ArgumentTypeError("--providers must not repeat a provider key")
    return keys


def run_probe(
    *, copies: int, trials: int, warmup: int, providers: tuple[str, ...], k: int, concurrency: int = 1
) -> dict[str, Any]:
    base = generate_synthetic_dataset(seed=SOURCE_SEED)
    scaled = _scaled_bundle(base, copies=copies, source_seed=SOURCE_SEED)
    started = datetime.now(UTC).isoformat()
    with tempfile.TemporaryDirectory(prefix="crab-scale-probe-") as temp_dir:
        workspace = Workspace(Path(temp_dir) / "workspace")
        workspace.initialize()
        dataset_store = DatasetStore(workspace)
        dataset_store.save(scaled)
        bundle = dataset_store.load(scaled.manifest.id, scaled.manifest.version)
        config = RunConfig(
            name=f"Synthetic scale probe ({copies}x corpus)",
            dataset_id=bundle.manifest.id,
            dataset_version=bundle.manifest.version,
            dataset_sha256=content_sha256(bundle),
            providers=[default_provider_config(key) for key in providers],
            k=k,
            concurrency=concurrency,
            max_retries=1,
            backoff_seconds=0.0,
            timeout_seconds=2.0,
            bootstrap_samples=100,
            seed=BENCHMARK_SEED,
            store_raw_responses=False,
        )
        result_statuses: list[str] = []
        timings: list[float] = []
        with RunStore(workspace) as store:
            for trial_index in range(warmup + trials):
                started_at = time.perf_counter()
                result = run_benchmark(
                    store=store,
                    workspace=workspace,
                    bundle=bundle,
                    config=config,
                )
                elapsed = time.perf_counter() - started_at
                result_statuses.append(str(result["status"]))
                if result["status"] != "completed":
                    raise RuntimeError(f"probe trial ended with status {result['status']!r}")
                if trial_index >= warmup:
                    timings.append(round(elapsed, 4))
    if not timings:
        raise RuntimeError("no measured trials were run")
    pairs_per_run = len(scaled.queries) * len(providers)
    throughputs = [round(pairs_per_run / elapsed, 4) for elapsed in timings]
    return {
        "probe": "synthetic-local-scale-v2",
        "note": "Local synthetic engineering probe only; not enterprise or vendor quality evidence and not an SLA.",
        "started_at": started,
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "machine": platform.machine(),
        },
        "dataset": {
            "id": scaled.manifest.id,
            "source_seed": SOURCE_SEED,
            "benchmark_seed": BENCHMARK_SEED,
            "corpus_copies": copies,
            "documents": len(scaled.documents),
            "queries": len(scaled.queries),
            "judgments": len(scaled.judgments),
            "corpus_characters": sum(len(document.text) for document in scaled.documents),
        },
        "workload": {
            "providers": list(providers),
            "k": k,
            "concurrency": concurrency,
            "pairs_per_run": len(scaled.queries) * len(providers),
            "warmup_trials": warmup,
            "measured_trials": trials,
        },
        "run_benchmark_seconds": {
            "trials": timings,
            "median": round(statistics.median(timings), 4),
            "min": round(min(timings), 4),
            "max": round(max(timings), 4),
        },
        "run_benchmark_pairs_per_second": {
            "trials": throughputs,
            "median": round(statistics.median(throughputs), 4),
            "min": round(min(throughputs), 4),
            "max": round(max(throughputs), 4),
            "definition": "pairs_per_run / wall-clock run_benchmark seconds, inclusive of runner, store and reporting overhead; local engineering measurement only",
        },
        "process_peak_rss_mib": _peak_rss_mib(),
        "all_trial_statuses": sorted(set(result_statuses)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--copies", type=int, default=100, help="Corpus copies (1 = original 52-document corpus).")
    parser.add_argument("--trials", type=int, default=3, help="Measured timed run_benchmark trials.")
    parser.add_argument("--warmup", type=int, default=1, help="Untimed warm-up run_benchmark trials.")
    parser.add_argument(
        "--providers",
        type=_parse_providers,
        default="local-bm25,local-hybrid",
        help="Comma-separated built-in local provider keys.",
    )
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--concurrency", type=int, default=1, help="RunConfig worker concurrency (1..32).")
    parser.add_argument("--json", action="store_true", help="Emit only the probe JSON report.")
    args = parser.parse_args()
    if args.copies < 1:
        parser.error("--copies must be at least 1")
    if args.trials < 1:
        parser.error("--trials must be at least 1")
    if args.warmup < 0:
        parser.error("--warmup must be at least 0")
    if not 1 <= args.k <= 1000:
        parser.error("--k must be between 1 and 1000")
    if not 1 <= args.concurrency <= 32:
        parser.error("--concurrency must be between 1 and 32")

    report = run_probe(
        copies=args.copies,
        trials=args.trials,
        warmup=args.warmup,
        providers=args.providers,
        k=args.k,
        concurrency=args.concurrency,
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    dataset = report["dataset"]
    timing = report["run_benchmark_seconds"]
    workload = report["workload"]
    print("Synthetic local scale probe (engineering measurement only, not a quality/SLA claim)")
    print(
        f"  {dataset['documents']} docs · {dataset['queries']} queries · {dataset['judgments']} judgments · "
        f"providers: {', '.join(workload['providers'])} · k={workload['k']} · concurrency={workload['concurrency']} · pairs/run={workload['pairs_per_run']}"
    )
    print(
        f"  run_benchmark seconds: median {timing['median']:.3f} "
        f"(min {timing['min']:.3f}, max {timing['max']:.3f}; {workload['measured_trials']} measured, "
        f"{workload['warmup_trials']} warmup)"
    )
    throughput = report["run_benchmark_pairs_per_second"]
    print(
        f"  run_benchmark pairs/second: median {throughput['median']:.2f} "
        f"(min {throughput['min']:.2f}, max {throughput['max']:.2f}; derived from wall-clock seconds, inclusive of runner/storage overhead)"
    )
    print(f"  process peak RSS: {report['process_peak_rss_mib']} MiB · Python {report['environment']['python']} · {report['environment']['platform']}")
    print("  No enterprise, vendor-quality, wall-clock guarantee or CI threshold is implied.")


if __name__ == "__main__":
    main()

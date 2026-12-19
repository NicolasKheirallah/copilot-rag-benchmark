"""Authenticated loopback API and static server for the local Fluent UI.

The server is loopback-only. Every /api route requires a random per-process
bearer token; Host and Origin are validated to reduce DNS-rebinding and
cross-origin request risk. There is no cloud backend.
"""

from __future__ import annotations

import contextlib
import hashlib
import hmac
import json
import math
import mimetypes
import os
import secrets
import sys
import tempfile
import threading
import time
import traceback
import webbrowser
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlsplit

from pydantic import ValidationError

from . import __version__
from .analysis import (
    build_provider_summaries,
    build_query_detail,
    build_run_detail,
    build_threshold_sensitivity,
    compare_runs,
    get_run_context,
    regression_gate,
)
from .answer_evaluation import evaluate_answers_for_run, validate_answer_artifact_payload
from .cancellation import cancellation_scope
from .datasets import DatasetStore, content_sha256, validate_bundle
from .errors import (
    BenchmarkError,
    ConfigError,
    ConflictError,
    DatasetValidationError,
    NotFoundError,
    RunLeaseConflictError,
    RunStateError,
)
from .evaluation_workflow import build_evaluation_workflow
from .extractive_answers import EXTRACTIVE_ANSWER_DEFAULTS, generate_extractive_answers_for_run
from .judge_ensemble import summarize_judge_ensemble
from .judge_overrides import judge_override_report, record_judge_override
from .llm_answer_generation import (
    LLMGenerationCallError,
    LLMGenerationConfig,
    LLMGenerationOutputError,
    generate_llm_answers_for_run,
)
from .llm_judge import JudgeModelConfig, is_loopback_endpoint, judge_answers_for_run
from .llm_requests import LLMRequestRegistry
from .models import DatasetBundle, ProviderConfig, RunConfig
from .providers import BUILTIN_PROVIDER_KEYS, provider_definitions
from .reporting import (
    SUPPORTED_REPORT_FORMATS,
    attach_evaluation_supplement,
    iter_csv_report,
    iter_html_report,
    iter_json_report,
    iter_markdown_report,
    render_report,
)
from .reviews import build_review_queue, record_annotation_review, review_history
from .runner import (
    cancel_run,
    create_retry_failed_run,
    create_run,
    execute_run,
    pause_run,
    preflight_config,
)
from .store import RunStore
from .util import new_id
from .workspace import Workspace, bootstrap_workspace, seed_demo_dataset

MAX_BODY_BYTES = 2_000_000
MAX_REPORT_BYTES = 64 * 1024 * 1024
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
TERMINAL_RUN_STATUSES = {"completed", "completed_with_errors", "failed", "cancelled"}
REPORT_FILENAMES = {"md": "md", "markdown": "md", "html": "html", "json": "json", "csv": "csv"}
REPORT_CHUNK_CHARS = 65_536
# Completed in-process jobs are retained for one hour and at most 128 terminal
# records. Active jobs are never evicted. Evicted lookups return NOT_FOUND.
JOB_TERMINAL_RETENTION_SECONDS = 3600.0
JOB_HISTORY_LIMIT = 128


def _utf8_chunks(text: str, *, chunk_chars: int = REPORT_CHUNK_CHARS) -> Iterator[bytes]:
    if chunk_chars < 1:
        raise ValueError("chunk_chars must be at least 1")
    for start in range(0, len(text), chunk_chars):
        yield text[start : start + chunk_chars].encode("utf-8")


def _utf8_length(text: str, *, chunk_chars: int = REPORT_CHUNK_CHARS) -> int:
    return sum(len(chunk) for chunk in _utf8_chunks(text, chunk_chars=chunk_chars))


class Abort(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def _utc_now_text() -> str:
    return datetime.now(UTC).isoformat()


_PROVIDER_SELECTION_FIELDS = frozenset(
    {
        "provider", "key", "id", "name", "settings", "execution_mode",
        "corpus_binding", "indexing_status", "index_freshness",
        "index_snapshot_id", "index_snapshot_sha256", "notes",
    }
)

_BENCHMARK_PAYLOAD_FIELDS = frozenset(
    {
        "dataset_id", "dataset_version", "name", "k", "concurrency", "bootstrap_samples",
        "store_raw_responses", "providers", "seed", "metrics", "query_ids",
        "relevance_threshold", "unjudged_relevance", "max_retries", "backoff_seconds",
        "timeout_seconds", "notes",
    }
)


def build_config_from_payload(
    payload: dict[str, Any],
    *,
    bundle: DatasetBundle,
    workspace: Workspace,
) -> RunConfig:
    """Build a validated RunConfig from the Benchmark Builder request body."""

    if not isinstance(payload, dict):
        raise ConfigError("Request body must be a JSON object.")
    unknown_payload_fields = sorted(set(payload) - _BENCHMARK_PAYLOAD_FIELDS)
    if unknown_payload_fields:
        raise ConfigError(
            "Unknown benchmark payload field(s): " + ", ".join(unknown_payload_fields)
        )
    requested_dataset = payload.get("dataset_id")
    if requested_dataset is not None and requested_dataset != bundle.manifest.id:
        raise ConfigError("dataset_id in the request does not match the loaded dataset.")
    requested_version = payload.get("dataset_version")
    if requested_version is not None and requested_version != bundle.manifest.version:
        raise ConfigError("dataset_version in the request does not match the loaded dataset.")
    raw_providers = payload.get("providers")
    if not isinstance(raw_providers, list) or not raw_providers:
        raise ConfigError("Select at least one provider.")
    definitions = {definition["key"]: definition for definition in provider_definitions()}
    dataset_sha = content_sha256(bundle)
    configs: list[ProviderConfig] = []
    for raw_provider in raw_providers:
        if isinstance(raw_provider, str):
            raw_provider = {"provider": raw_provider}
        if not isinstance(raw_provider, dict):
            raise ConfigError("Each provider selection must be an object or provider key.")
        unknown_selection_fields = sorted(set(raw_provider) - _PROVIDER_SELECTION_FIELDS)
        if unknown_selection_fields:
            raise ConfigError(
                "Unknown provider selection field(s): " + ", ".join(unknown_selection_fields)
            )
        key = raw_provider.get("provider") or raw_provider.get("key")
        if not isinstance(key, str):
            raise ConfigError("Provider key must be a string.")
        if key not in definitions:
            raise ConfigError(f"Unknown provider key: {key!r}")
        definition = definitions[key]
        supplied_settings = raw_provider.get("settings") or {}
        if not isinstance(supplied_settings, dict):
            raise ConfigError(f"Provider '{key}' settings must be an object.")
        merged_settings = dict(definition["default_settings"])
        merged_settings.update(supplied_settings)
        mode = raw_provider.get("execution_mode") or definition.get(
            "default_execution_mode", "local" if definition["execution_modes"] == ["local"] else "live"
        )
        if mode not in definition["execution_modes"]:
            raise ConfigError(
                f"Provider '{key}' does not support execution_mode '{mode}'. Choose from: "
                f"{', '.join(definition['execution_modes'])}."
            )
        local = mode == "local"
        provider_id = raw_provider.get("id") or key
        provider_name = raw_provider.get("name") or definition["name"]
        corpus_binding = raw_provider.get("corpus_binding")
        indexing_status = raw_provider.get("indexing_status")
        index_freshness = raw_provider.get("index_freshness")
        index_snapshot_id = raw_provider.get("index_snapshot_id")
        index_snapshot_sha256 = raw_provider.get("index_snapshot_sha256")
        index_snapshot_signature = raw_provider.get("index_snapshot_signature")
        if local:
            corpus_binding = dataset_sha
            indexing_status = "complete"
            index_freshness = None
            index_snapshot_id = None
            index_snapshot_sha256 = None
            index_snapshot_signature = None
        else:
            indexing_status = indexing_status or "unknown"
        try:
            configs.append(
                ProviderConfig(
                    id=provider_id,
                    provider=key,
                    name=provider_name,
                    settings=merged_settings,
                    execution_mode=mode,
                    corpus_binding=corpus_binding,
                    indexing_status=indexing_status,
                    index_freshness=index_freshness,
                    index_snapshot_id=index_snapshot_id,
                    index_snapshot_sha256=index_snapshot_sha256,
                    index_snapshot_signature=index_snapshot_signature,
                    notes=raw_provider.get("notes"),
                )
            )
        except ValidationError as exc:
            raise ConfigError(
                f"Invalid provider configuration for '{key}': {exc.errors()[0].get('msg', str(exc))}"
            ) from exc
    workspace_config = workspace.config()
    fields: dict[str, Any] = {}
    for field in (
        "metrics",
        "query_ids",
        "relevance_threshold",
        "unjudged_relevance",
        "max_retries",
        "backoff_seconds",
        "timeout_seconds",
        "bootstrap_samples",
        "store_raw_responses",
        "notes",
    ):
        if field in payload:
            fields[field] = payload[field]
    try:
        return RunConfig(
            name=str(payload.get("name") or f"{bundle.manifest.name} · UI benchmark"),
            dataset_id=bundle.manifest.id,
            dataset_version=bundle.manifest.version,
            dataset_sha256=dataset_sha,
            providers=configs,
            k=payload.get("k", workspace_config.defaults.k),
            concurrency=payload.get("concurrency", workspace_config.defaults.concurrency),
            max_retries=fields.pop("max_retries", workspace_config.defaults.max_retries),
            bootstrap_samples=fields.pop("bootstrap_samples", workspace_config.defaults.bootstrap_samples),
            seed=payload.get("seed", 20260717),
            store_raw_responses=fields.pop(
                "store_raw_responses", workspace_config.privacy.store_raw_responses
            ),
            **fields,
        )
    except ValidationError as exc:
        first = exc.errors()[0] if exc.errors() else {}
        raise ConfigError(f"Invalid benchmark configuration: {first.get('msg', str(exc))}") from exc


def _load_bundle(payload: dict[str, Any], workspace: Workspace) -> DatasetBundle:
    dataset_id = payload.get("dataset_id") or "synthetic-enterprise"
    dataset_version = payload.get("dataset_version")
    return DatasetStore(workspace).load(str(dataset_id), str(dataset_version) if dataset_version else None)


def _readiness_advisories(config: RunConfig) -> list[str]:
    definitions = {definition["key"]: definition for definition in provider_definitions()}
    advisories: list[str] = []
    for provider in config.providers:
        if provider.execution_mode == "fixture":
            advisories.append(
                f"{provider.name}: fixture execution is for adapter validation only and cannot support a live performance claim."
            )
        elif provider.execution_mode == "live":
            definition = definitions[provider.provider]
            env_name = definition.get("credential_env")
            if env_name and not os.environ.get(env_name):
                advisories.append(
                    f"{provider.name}: ${env_name} is not present in the server environment. "
                    "The OS keychain may still hold a token, or you can configure a fixture for offline validation."
                )
    return advisories


def _compact_overview_provider(summary: dict[str, Any]) -> dict[str, Any]:
    return {
        "provider_id": summary["provider_id"],
        "name": summary["name"],
        "provider_key": summary["provider_key"],
        "execution_mode": summary["execution_mode"],
        "k": summary["k"],
        "queries_completed": summary["queries_completed"],
        "queries_failed": summary["queries_failed"],
        "queries_attempted": summary["queries_attempted"],
        "error_rate": summary["error_rate"],
        "metrics": summary["metrics"],
        "latency": summary["latency"],
        "cost": summary["cost"],
        "throughput": summary["throughput"],
        "failure_breakdown": summary["failure_breakdown"],
    }


def _overview(workspace: Workspace, store: RunStore) -> dict[str, Any]:
    dataset_store = DatasetStore(workspace)
    dataset_summaries = dataset_store.list_summaries()
    dataset_lookup = {
        f"{summary['manifest']['id']}@{summary['manifest']['version']}": summary
        for summary in dataset_summaries
    }
    runs = store.list_runs()
    for run in runs:
        summary = dataset_lookup.get(f"{run['dataset_id']}@{run['dataset_version']}")
        run["synthetic"] = summary["manifest"]["synthetic"] if summary else None
        run["dataset_query_count"] = summary["stats"]["queries"] if summary else None
    completed = [
        run
        for run in runs
        if run["status"] in {"completed", "completed_with_errors"} and run["completed_items"] > 0
    ]
    quality_trend: list[dict[str, Any]] = []
    performance_trend: list[dict[str, Any]] = []
    latest_providers: list[dict[str, Any]] = []
    latest_run: dict[str, Any] | None = completed[0] if completed else None
    trend_runs = list(reversed(completed[:15]))
    settled_summaries: dict[str, list[dict[str, Any]]] = {}

    def _settled_summaries(run: dict[str, Any]) -> list[dict[str, Any]]:
        cached = settled_summaries.get(run["id"])
        if cached is not None:
            return cached
        record = store.require_run(run["id"])
        summaries = build_provider_summaries(record, store.summary_items(run["id"]))
        settled_summaries[run["id"]] = summaries
        return summaries

    for run in trend_runs:
        record = store.require_run(run["id"])
        summaries = _settled_summaries(run)
        k = record.config.k
        for provider in summaries:
            metrics = provider["metrics"]
            point = {
                "run_id": run["id"],
                "run_name": run["name"],
                "created_at": run["created_at"],
                "provider_id": provider["provider_id"],
                "provider_name": provider["name"],
                "provider_key": provider["provider_key"],
                "execution_mode": provider["execution_mode"],
                "k": k,
                "synthetic": run.get("synthetic"),
                "dataset_id": run["dataset_id"],
                "dataset_version": run["dataset_version"],
                "dataset_sha256": run["dataset_sha256"],
                "queries_completed": provider["queries_completed"],
                "queries_attempted": provider["queries_attempted"],
                "queries_failed": provider["queries_failed"],
            }
            for metric_name in ("ndcg", "recall", "mrr", "precision"):
                point[metric_name] = metrics.get(f"{metric_name}@{k}", {}).get("value")
            quality_trend.append(point)
            performance_trend.append(
                {
                    "run_id": run["id"],
                    "run_name": run["name"],
                    "created_at": run["created_at"],
                    "provider_id": provider["provider_id"],
                    "provider_name": provider["name"],
                    "provider_key": provider["provider_key"],
                    "execution_mode": provider["execution_mode"],
                    "k": k,
                    "synthetic": run.get("synthetic"),
                    "dataset_id": run["dataset_id"],
                    "dataset_version": run["dataset_version"],
                    "dataset_sha256": run["dataset_sha256"],
                    "queries_completed": provider["queries_completed"],
                    "queries_attempted": provider["queries_attempted"],
                    "queries_failed": provider["queries_failed"],
                    "p95_ms": provider["latency"].get("p95_ms"),
                    "p50_ms": provider["latency"].get("p50_ms"),
                    "mean_ms": provider["latency"].get("mean_ms"),
                    "completed_calls_per_second": provider["throughput"].get("completed_calls_per_second"),
                    "terminal_calls_per_second": provider["throughput"].get("terminal_calls_per_second"),
                    "window_seconds": provider["throughput"].get("window_seconds"),
                    "error_rate": provider["error_rate"],
                    "retry_count": provider["cost"].get("retry_count", 0),
                    "throttled_count": provider["cost"].get("throttled_count", 0),
                }
            )
    if latest_run:
        record = store.require_run(latest_run["id"])
        # The latest run is usually also one of the 15 trend entries. Reuse its
        # evaluation summaries rather than decoding it a second time.
        summaries = _settled_summaries(latest_run)
        latest_providers = [
            _compact_overview_provider(summary) for summary in summaries
        ]
        latest_run = next(run for run in runs if run["id"] == latest_run["id"])

    alerts: list[dict[str, Any]] = []
    if latest_run and latest_providers:
        newest_record = store.require_run(latest_run["id"])
        # compare_runs rejects a different content digest. Skip replaced dataset versions
        # so an older run from the same frozen snapshot can still be used as baseline.
        for provider_summary in latest_providers:
            provider_id = provider_summary["provider_id"]
            latest_provider_summary = next(
                summary for summary in _settled_summaries(latest_run)
                if summary["provider_id"] == provider_id
            )
            latest_metric = latest_provider_summary.get("metrics", {}).get(
                f"ndcg@{newest_record.config.k}", {}
            )
            latest_value = latest_metric.get("failure_penalized_mean")
            baseline = None
            comparison = None
            for candidate in completed[1:]:
                if not (
                    provider_id in {entry["id"] for entry in candidate["providers"]}
                    and candidate["k"] == latest_run["k"]
                    and candidate["dataset_id"] == latest_run["dataset_id"]
                    and candidate["dataset_version"] == latest_run["dataset_version"]
                    and candidate["dataset_sha256"] == newest_record.config.dataset_sha256
                    and candidate["relevance_threshold"] == newest_record.config.relevance_threshold
                ):
                    continue
                try:
                    candidate_summary = next(
                        (summary for summary in _settled_summaries(candidate)
                         if summary["provider_id"] == provider_id),
                        None,
                    )
                    candidate_metric = (
                        candidate_summary.get("metrics", {}).get(
                            f"ndcg@{newest_record.config.k}", {}
                        )
                        if candidate_summary is not None else {}
                    )
                    candidate_value = candidate_metric.get("failure_penalized_mean")
                    # Cheap pre-screen: only a pre-declared drop of at least the
                    # alert threshold can become a paired regression. Normal
                    # overview rendering therefore never loads full responses
                    # for a compare that cannot alert.
                    if (
                        latest_value is None
                        or candidate_value is None
                        or candidate_value - latest_value > -0.02
                    ):
                        continue
                    candidate_comparison = compare_runs(
                        store,
                        workspace,
                        left_run_id=candidate["id"],
                        left_provider_id=provider_id,
                        right_run_id=latest_run["id"],
                        right_provider_id=provider_id,
                        bootstrap_samples=min(500, newest_record.config.bootstrap_samples or 500),
                    )
                except BenchmarkError:
                    continue
                if not candidate_comparison.get("rankings_allowed"):
                    continue
                baseline = candidate
                comparison = candidate_comparison
                break
            if baseline is None or comparison is None:
                continue
            metric_key = f"ndcg@{newest_record.config.k}"
            metric = comparison.get("metrics", {}).get(metric_key)
            if not metric:
                continue
            difference = metric.get("difference")
            ci_high = metric.get("ci_high")
            if (
                difference is not None
                and ci_high is not None
                and difference <= -0.02
                and ci_high < 0
                and comparison.get("rankings_allowed")
            ):
                alerts.append(
                    {
                        "id": f"regression:{latest_run['id']}:{provider_id}:{metric_key}",
                        "severity": "warning",
                        "title": f"{provider_summary['name']}: possible {metric_key} regression",
                        "detail": (
                            f"nDCG difference {difference:+.3f} versus baseline run {baseline['id']} "
                            f"(paired 95% CI {metric.get('ci_low'):+.3f} to {ci_high:+.3f}, n={metric.get('n')}); "
                            f"threshold is −0.020 with the interval entirely below zero."
                        ),
                        "run_id": latest_run["id"],
                        "baseline_run_id": baseline["id"],
                        "provider_id": provider_id,
                        "metric": metric_key,
                        "difference": difference,
                        "ci_low": metric.get("ci_low"),
                        "ci_high": ci_high,
                        "n": metric.get("n"),
                        "synthetic": latest_run.get("synthetic"),
                    }
                )

    language_totals: dict[str, int] = {}
    for summary in dataset_summaries:
        for language, count in summary["stats"].get("query_languages", {}).items():
            language_totals[language] = language_totals.get(language, 0) + count
    definitions = provider_definitions()
    workspace_config = workspace.config()
    return {
        "ok": True,
        "generated_at": _utc_now_text(),
        "app": {
            "name": "Copilot RAG Benchmark",
            "version": __version__,
            "phase": "v0.1 foundation",
            "workspace": str(workspace.root),
        },
        "datasets": {
            "count": len(dataset_summaries),
            "documents": sum(item["stats"]["documents"] for item in dataset_summaries),
            "queries": sum(item["stats"]["queries"] for item in dataset_summaries),
            "judgments": sum(item["stats"]["judgments"] for item in dataset_summaries),
            "query_languages": language_totals,
        },
        "providers": {
            "built_in": sum(1 for definition in definitions if definition["key"] in BUILTIN_PROVIDER_KEYS),
            "available": len(definitions),
            "local_ready": sum(1 for definition in definitions if definition["runnable_now"]),
            "live_verified": 0,
            "credentials_detected": sum(
                1 for definition in definitions if definition.get("credential_present") is True
            ),
        },
        "runs": {
            "total": len(runs),
            "completed": sum(1 for run in runs if run["status"] in {"completed", "completed_with_errors"}),
            "active": sum(
                1 for run in runs if run["status"] in {"pending", "running", "paused", "cancelling"}
            ),
            "failed": sum(1 for run in runs if run["status"] == "failed"),
        },
        "recent_runs": runs[:8],
        "active_runs": [
            run for run in runs
            if run["status"] in {"pending", "running", "paused", "cancelling"}
        ],
        "latest_run": latest_run,
        "latest_providers": latest_providers,
        "quality_trend": quality_trend,
        "performance_trend": performance_trend,
        "regression_alerts": alerts,
        "defaults": workspace_config.defaults.model_dump(mode="json"),
        "privacy": workspace_config.privacy.model_dump(mode="json"),
        "workspace_config_name": workspace_config.name,
        "supported_report_formats": list(SUPPORTED_REPORT_FORMATS),
    }


class JobManager:
    """In-process benchmark job registry with a single run ownership rule."""

    def __init__(self, workspace: Workspace, *, max_workers: int = 2) -> None:
        self.workspace = workspace
        self._lock = threading.RLock()
        self._jobs: dict[str, dict[str, Any]] = {}
        self._active_runs: dict[str, str] = {}
        self._terminal_at: dict[str, float] = {}
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="rab-api-job")
        self._closed = False

    def _prune_jobs(self) -> None:
        """Expire terminal job records while retaining active and recent ones."""
        now = time.monotonic()
        active_ids = set(self._active_runs.values())
        for job_id in list(self._jobs):
            job = self._jobs[job_id]
            if job_id in active_ids or job["status"] not in {"settled", "failed"}:
                continue
            ended = self._terminal_at.get(job_id, now)
            if now - ended > JOB_TERMINAL_RETENTION_SECONDS:
                self._jobs.pop(job_id, None)
                self._terminal_at.pop(job_id, None)
        terminal = sorted(
            (job_id for job_id, job in self._jobs.items()
             if job_id not in active_ids and job["status"] in {"settled", "failed"}),
            key=lambda job_id: self._terminal_at.get(job_id, 0.0),
        )
        for job_id in terminal[: max(0, len(terminal) - JOB_HISTORY_LIMIT)]:
            self._jobs.pop(job_id, None)
            self._terminal_at.pop(job_id, None)

    def active_for(self, run_id: str) -> str | None:
        with self._lock:
            return self._active_runs.get(run_id)

    def get(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            self._prune_jobs()
            job = self._jobs.get(job_id)
            return dict(job) if job else None

    def submit(self, run_id: str) -> dict[str, Any]:
        with self._lock:
            self._prune_jobs()
            if self._closed:
                raise ConflictError("The local API server is shutting down.")
            existing = self._active_runs.get(run_id)
            if existing:
                raise ConflictError(f"Run {run_id} already has active job {existing}.")
            # A lease may belong to another process/store. Refuse contention
            # before creating a job so it cannot be mistaken for worker failure.
            with RunStore(self.workspace) as store:
                owner = store.lease_owner(run_id)
            if owner is not None:
                raise ConflictError(f"Run {run_id} already has an active execution owner.")
            if len(self._active_runs) >= 8:
                raise ConflictError("Too many active local benchmark jobs; wait for one to finish.")
            job_id = new_id("job")
            job = {
                "job_id": job_id,
                "run_id": run_id,
                "status": "queued",
                "created_at": _utc_now_text(),
                "started_at": None,
                "finished_at": None,
                "error": None,
            }
            self._jobs[job_id] = job
            self._active_runs[run_id] = job_id
            self._executor.submit(self._run_job, job_id, run_id)
            return dict(job)

    def _update(self, job_id: str, **fields: Any) -> None:
        with self._lock:
            if job_id in self._jobs:
                self._jobs[job_id].update(fields)
                if fields.get("status") in {"settled", "failed"}:
                    self._terminal_at[job_id] = time.monotonic()
                self._prune_jobs()

    def _run_job(self, job_id: str, run_id: str) -> None:
        self._update(job_id, status="running", started_at=_utc_now_text())
        error_text: str | None = None
        try:
            with RunStore(self.workspace) as store:
                current = store.require_run(run_id)
                if current.status in TERMINAL_RUN_STATUSES:
                    # A queued benchmark may be cancelled before its worker
                    # begins. That is a legitimate terminal state, not a job
                    # failure; report it as settled and leave the checkpointed
                    # run untouched.
                    return
                execute_run(store=store, workspace=self.workspace, run_id=run_id)
        except RunLeaseConflictError as exc:
            # Contention with another live owner: do not alter the shared run
            # or emit job_failed. The job itself reports the conflict.
            error_text = f"{type(exc).__name__}: {str(exc)[:300]}"
        except Exception as exc:
            candidate_error = f"{type(exc).__name__}: {str(exc)[:300]}"
            try:
                with RunStore(self.workspace) as store:
                    current = store.get_run(run_id)
                    if current is not None and current.status in TERMINAL_RUN_STATUSES:
                        # A cancel/control request can win the race just after
                        # the job began. The terminal run is the authoritative
                        # result; do not overwrite it with a job failure.
                        error_text = None
                    elif current is not None and current.status == "cancelling":
                        # The cancelling request won the finalization race.
                        # Complete cancellation instead of overwriting it with
                        # a paused/job-failed state.
                        try:
                            if store.lease_owner(run_id) is None or isinstance(exc, RunStateError):
                                store.finalize_run(run_id)
                            finalized = store.require_run(run_id)
                            error_text = None if finalized.status in TERMINAL_RUN_STATUSES else candidate_error
                        except Exception:
                            error_text = candidate_error
                    else:
                        error_text = candidate_error
                        traceback.print_exc(file=sys.stderr)
                        if current:
                            store.set_run_status(
                                run_id,
                                "paused",
                                allowed_from={"pending", "running", "paused"},
                                event="job_failed",
                                payload={"message": error_text},
                            )
            except Exception:
                error_text = candidate_error
                traceback.print_exc(file=sys.stderr)
        finally:
            with self._lock:
                self._active_runs.pop(run_id, None)
            self._update(
                job_id,
                status="failed" if error_text else "settled",
                finished_at=_utc_now_text(),
                error=error_text,
            )

    def shutdown(self) -> None:
        with self._lock:
            self._closed = True
        self._executor.shutdown(wait=False, cancel_futures=True)


class RAGBenchmarkHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        server_address: tuple[str, int],
        *,
        workspace: Workspace,
        token: str,
        ui_dir: Path | None,
        jobs: JobManager | None = None,
    ) -> None:
        self.workspace = workspace
        self.api_token = token
        self.ui_dir = ui_dir
        self.jobs = jobs or JobManager(workspace)
        self._owns_jobs = jobs is None
        self.llm_requests = LLMRequestRegistry()
        self._setup_lock = threading.Lock()
        # Serialize Idempotency-Key lookup/create/save for this server while
        # the records themselves are stored durably in SQLite.
        self.idempotency_lock = threading.Lock()
        super().__init__(server_address, LocalAPIHandler)

    def server_close(self) -> None:
        super().server_close()
        self.llm_requests.cancel_all()
        if self._owns_jobs:
            self.jobs.shutdown()


class LocalAPIHandler(BaseHTTPRequestHandler):
    server_version = f"CopilotRAGBenchmark/{__version__}"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    server: RAGBenchmarkHTTPServer

    # ---------- response helpers ----------

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Intentionally quiet: request paths must never end up in logs with query tokens.
        return

    def _send_response_headers(
        self,
        status: int,
        content_type: str,
        content_length: int,
        *,
        headers: dict[str, str] | None = None,
        cache_control: str = "no-store",
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(content_length))
        self.send_header("Cache-Control", cache_control)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()

    def _send_bytes(
        self,
        status: int,
        body: bytes,
        content_type: str,
        *,
        headers: dict[str, str] | None = None,
        cache_control: str = "no-store",
    ) -> None:
        self._send_response_headers(
            status, content_type, len(body), headers=headers, cache_control=cache_control
        )
        if self.command != "HEAD":
            with contextlib.suppress(BrokenPipeError, ConnectionResetError):
                self.wfile.write(body)

    def _send_text(
        self,
        status: int,
        text: str,
        content_type: str,
        *,
        headers: dict[str, str] | None = None,
        cache_control: str = "no-store",
    ) -> None:
        encoded_length = _utf8_length(text)
        self._send_response_headers(
            status, content_type, encoded_length, headers=headers, cache_control=cache_control
        )
        if self.command != "HEAD":
            with contextlib.suppress(BrokenPipeError, ConnectionResetError):
                for chunk in _utf8_chunks(text):
                    self.wfile.write(chunk)

    def _send_text_stream(
        self,
        status: int,
        chunks: Iterator[str],
        content_length: int,
        content_type: str,
        *,
        headers: dict[str, str] | None = None,
        cache_control: str = "no-store",
    ) -> None:
        self._send_response_headers(
            status, content_type, content_length, headers=headers, cache_control=cache_control
        )
        if self.command != "HEAD":
            with contextlib.suppress(BrokenPipeError, ConnectionResetError):
                for text_chunk in chunks:
                    self.wfile.write(text_chunk.encode("utf-8"))

    def _json(self, status: int, payload: Any, *, headers: dict[str, str] | None = None) -> None:
        self._last_json_response: tuple[int, dict[str, Any]] | None = (status, payload)
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self._send_bytes(status, body, "application/json; charset=utf-8", headers=headers)

    def _idempotency_identity(
        self, path: str, payload: dict[str, Any]
    ) -> tuple[str, str, str] | None:
        """Return (scope, key, canonical request digest) for supported POST routes."""
        raw_key = self.headers.get("Idempotency-Key")
        if raw_key is None:
            return None
        key = raw_key.strip()
        if not key or len(key) > 200 or any(ord(char) < 33 or ord(char) > 126 for char in key):
            raise ConfigError(
                "Idempotency-Key must be 1-200 visible ASCII characters without spaces."
            )
        segments = [unquote(segment) for segment in path.rstrip("/").split("/") if segment]
        if segments == ["api", "benchmarks"]:
            scope = "benchmarks"
        elif len(segments) == 4 and segments[:2] == ["api", "runs"] and segments[3] == "retry-failed":
            scope = f"retry-failed:{segments[2]}"
        elif len(segments) == 4 and segments[:2] == ["api", "datasets"] and segments[3] == "reviews":
            scope = f"dataset-reviews:{segments[2]}"
        elif len(segments) == 4 and segments[:2] == ["api", "judge-evaluations"] and segments[3] == "overrides":
            scope = f"judge-overrides:{segments[2]}"
        else:
            return None
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        fingerprint = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return scope, key, fingerprint

    def _error(self, status: int, code: str, message: str, *, headers: dict[str, str] | None = None) -> None:
        self._json(status, {"ok": False, "error": {"code": code, "message": message}}, headers=headers)

    # ---------- request guards ----------

    def _validate_host(self) -> bool:
        raw = self.headers.get("Host", "")
        try:
            parsed = urlsplit("//" + raw)
            hostname = parsed.hostname
            port = parsed.port
        except ValueError:
            hostname, port = None, None
        if hostname not in LOOPBACK_HOSTS:
            self._error(421, "INVALID_HOST", "This server only accepts loopback Host headers.")
            return False
        if port is not None and port != self.server.server_port:
            self._error(421, "INVALID_HOST", "Host port does not match this local server.")
            return False
        return True

    def _validate_origin(self) -> bool:
        origin = self.headers.get("Origin")
        if origin is None:
            return True
        try:
            parsed = urlsplit(origin)
            port = parsed.port or (
                80 if parsed.scheme == "http" else 443 if parsed.scheme == "https" else None
            )
        except ValueError:
            parsed, port = None, None
        if (
            parsed is None
            or parsed.scheme != "http"
            or parsed.hostname not in LOOPBACK_HOSTS
            or port != self.server.server_port
        ):
            self._error(403, "INVALID_ORIGIN", "Cross-origin requests are not accepted by the local engine.")
            return False
        return True

    def _authorized(self) -> bool:
        header = self.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            self._error(
                401,
                "UNAUTHORIZED",
                "A local session token is required. Open the authenticated launch URL printed by the server.",
                headers={"WWW-Authenticate": "Bearer"},
            )
            return False
        supplied = header[len("Bearer ") :].strip()
        if not supplied or not hmac.compare_digest(supplied, self.server.api_token):
            self._error(
                401,
                "UNAUTHORIZED",
                "The local session token is invalid.",
                headers={"WWW-Authenticate": "Bearer"},
            )
            return False
        return True

    def _read_json(self) -> dict[str, Any]:
        content_type = self.headers.get("Content-Type", "")
        if not content_type.lower().startswith("application/json"):
            raise Abort(415, "UNSUPPORTED_MEDIA_TYPE", "POST requests must use application/json.")
        raw_length = self.headers.get("Content-Length")
        try:
            length = int(raw_length) if raw_length is not None else 0
        except ValueError as exc:
            raise Abort(400, "INVALID_CONTENT_LENGTH", "Invalid Content-Length header.") from exc
        if length < 0 or length > MAX_BODY_BYTES:
            raise Abort(413, "BODY_TOO_LARGE", f"Request body exceeds the {MAX_BODY_BYTES}-byte local limit.")
        try:
            text = self.rfile.read(length).decode("utf-8") if length else "{}"
            payload = json.loads(text)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise Abort(400, "INVALID_JSON", "Request body is not valid UTF-8 JSON.") from exc
        if not isinstance(payload, dict):
            raise Abort(400, "INVALID_JSON", "Request body must be a JSON object.")
        return payload

    # ---------- HTTP methods ----------

    def do_GET(self) -> None:  # noqa: N802
        if not self._validate_host():
            return
        path = urlsplit(self.path).path
        if path == "/api" or path.startswith("/api/"):
            try:
                if not self._authorized():
                    return
                self._dispatch_get()
            except Abort as exc:
                self._error(exc.status, exc.code, exc.message)
            except BenchmarkError as exc:
                self._map_domain_error(exc)
            except Exception:
                traceback.print_exc(file=sys.stderr)
                self._error(
                    500,
                    "INTERNAL_ERROR",
                    "The local engine encountered an unexpected error. See the server terminal for diagnostics.",
                )
        else:
            self._serve_static(path)

    def do_HEAD(self) -> None:  # noqa: N802
        # Only static HEAD is useful; API clients should use GET.
        if not self._validate_host():
            return
        path = urlsplit(self.path).path
        if path == "/api" or path.startswith("/api/"):
            self._error(405, "METHOD_NOT_ALLOWED", "HEAD is not supported for API routes.")
        else:
            self._serve_static(path)

    def do_POST(self) -> None:  # noqa: N802
        if not self._validate_host() or not self._validate_origin():
            return
        path = urlsplit(self.path).path
        if not (path == "/api" or path.startswith("/api/")):
            self._error(404, "NOT_FOUND", "POST is only available on API routes.")
            return
        if not self._authorized():
            return
        try:
            self._last_json_response = None
            payload = self._read_json()
            idempotency = self._idempotency_identity(path, payload)
            if idempotency is None:
                self._dispatch_post(path, payload)
            else:
                scope, key, fingerprint = idempotency
                with self.server.idempotency_lock:
                    has_database = self.server.workspace.database_path.exists()
                    if not has_database:
                        self._dispatch_post(path, payload)
                    else:
                        with RunStore(self.server.workspace) as store:
                            claim, claim_token = store.claim_idempotency_request(scope, key, fingerprint)
                            cached = store.get_idempotency_response(scope, key) if claim == "replay" else None
                        if claim == "conflict":
                            raise ConflictError(
                                "Idempotency-Key was already used for a different request payload on this route."
                            )
                        if claim == "in_progress":
                            raise ConflictError(
                                "A request with this Idempotency-Key is already in progress; retry after it completes.",
                                code="IDEMPOTENCY_IN_PROGRESS",
                            )
                        if claim == "replay":
                            if cached is None:  # pragma: no cover - defensive against external row edits
                                raise RunStateError("Completed idempotency response is missing.")
                            self._json(
                                cached[1],
                                cached[2],
                                headers={"Idempotency-Replayed": "true"},
                            )
                        else:
                            try:
                                self._dispatch_post(path, payload)
                                response = self._last_json_response
                                if response is not None and 200 <= response[0] < 300:
                                    with RunStore(self.server.workspace) as store:
                                        store.complete_idempotency_request(
                                            scope,
                                            key,
                                            fingerprint,
                                            claim_token or "",
                                            response[0],
                                            response[1],
                                        )
                                else:
                                    with RunStore(self.server.workspace) as store:
                                        store.release_idempotency_request(scope, key, fingerprint, claim_token or "")
                            except BaseException:
                                with RunStore(self.server.workspace) as store:
                                    store.release_idempotency_request(scope, key, fingerprint, claim_token or "")
                                raise
        except Abort as exc:
            self._error(exc.status, exc.code, exc.message)
        except BenchmarkError as exc:
            self._map_domain_error(exc)
        except ValidationError as exc:
            self._error(
                400,
                "REQUEST_VALIDATION_ERROR",
                f"Request validation failed: {exc.errors()[0].get('msg', 'invalid request')}",
            )
        except Exception:
            traceback.print_exc(file=sys.stderr)
            self._error(
                500,
                "INTERNAL_ERROR",
                "The local engine encountered an unexpected error. See the server terminal for diagnostics.",
            )

    def _map_domain_error(self, exc: BenchmarkError) -> None:
        if isinstance(exc, NotFoundError):
            self._error(404, exc.code, exc.message)
        elif isinstance(exc, (ConflictError, RunStateError)):
            self._error(409, exc.code, exc.message)
        elif isinstance(exc, (ConfigError, DatasetValidationError)):
            self._error(400, exc.code, exc.message)
        else:
            self._error(500, exc.code, exc.message)

    # ---------- API routes ----------

    def _dispatch_get(self) -> None:
        parsed = urlsplit(self.path)
        path = parsed.path.rstrip("/") or "/"
        query = parse_qs(parsed.query, keep_blank_values=True)
        segments = [unquote(segment) for segment in path.split("/") if segment]
        # segments[0] == "api"
        if segments == ["api", "health"]:
            self._json(
                200,
                {
                    "ok": True,
                    "status": "healthy",
                    "service": "copilot-rag-benchmark",
                    "version": __version__,
                    "workspace": str(self.server.workspace.root),
                    "workspace_initialized": self.server.workspace.database_path.exists(),
                },
            )
            return
        if segments == ["api", "workspace", "status"]:
            self._json(
                200,
                {
                    "ok": True,
                    "initialized": self.server.workspace.database_path.exists(),
                    "workspace": str(self.server.workspace.root),
                    "version": __version__,
                },
            )
            return
        if not self.server.workspace.database_path.exists():
            raise Abort(
                409,
                "WORKSPACE_NOT_INITIALIZED",
                "This workspace has not been initialized. Open the app setup screen or run "
                "`copilot-rag-benchmark init` first.",
            )
        if segments == ["api", "overview"]:
            with RunStore(self.server.workspace) as store:
                self._json(200, _overview(self.server.workspace, store))
            return
        if segments == ["api", "providers"]:
            self._json(200, {"ok": True, "providers": provider_definitions()})
            return
        if segments == ["api", "datasets"]:
            self._json(200, {"ok": True, "datasets": DatasetStore(self.server.workspace).list_summaries()})
            return
        if len(segments) == 4 and segments[:2] == ["api", "datasets"] and segments[3] == "history":
            self._get_dataset_history(segments[2], query)
            return
        if len(segments) == 4 and segments[:2] == ["api", "datasets"] and segments[3] == "review-queue":
            self._get_dataset_review_queue(segments[2], query)
            return
        if len(segments) == 4 and segments[:2] == ["api", "datasets"] and segments[3] == "review-history":
            self._get_dataset_review_history(segments[2], query)
            return
        if len(segments) == 4 and segments[:2] == ["api", "judge-evaluations"] and segments[3] == "overrides":
            with RunStore(self.server.workspace) as store:
                payload = judge_override_report(store, segments[2])
            self._json(200, payload)
            return
        if len(segments) == 4 and segments[:2] == ["api", "datasets"] and segments[3] == "export":
            self._download_dataset_json(segments[2], query)
            return
        if len(segments) == 3 and segments[:2] == ["api", "datasets"]:
            self._get_dataset(segments[2], query)
            return
        if segments == ["api", "runs"]:
            dataset_lookup = {
                f"{item['manifest']['id']}@{item['manifest']['version']}": item["manifest"]["synthetic"]
                for item in DatasetStore(self.server.workspace).list_summaries()
            }
            raw_limit = query.get("limit", ["100"])[0]
            try:
                limit = int(raw_limit)
            except ValueError as exc:
                raise ConfigError("limit must be an integer from 1 to 200.") from exc
            if not 1 <= limit <= 200:
                raise ConfigError("limit must be an integer from 1 to 200.")
            cursor = query.get("cursor", [None])[0] or None
            search = query.get("q", [None])[0] or None
            with RunStore(self.server.workspace) as store:
                page = store.list_runs_page(limit=limit, cursor=cursor, search=search)
            runs = page["runs"]
            for run in runs:
                run["synthetic"] = dataset_lookup.get(f"{run['dataset_id']}@{run['dataset_version']}")
            self._json(200, {
                "ok": True,
                "runs": runs,
                "next_cursor": page["next_cursor"],
                "limit": page["limit"],
                "search": search,
            })
            return
        if len(segments) >= 3 and segments[:2] == ["api", "runs"]:
            if len(segments) == 4 and segments[3] == "judge-ensemble":
                raw_ids = query.get("evaluation_ids", [""])[0]
                evaluation_ids = [part.strip() for part in raw_ids.split(",") if part.strip()]
                if len(evaluation_ids) < 2 or len(set(evaluation_ids)) != len(evaluation_ids):
                    raise ConfigError("evaluation_ids must list at least two unique stored judge evaluation ids.")
                evaluations: list[dict[str, Any]] = []
                with RunStore(self.server.workspace) as store:
                    for evaluation_id in evaluation_ids:
                        item = store.get_judge_evaluation(evaluation_id)
                        if item is None or item["run_id"] != segments[2]:
                            raise NotFoundError(
                                f"Judge evaluation '{evaluation_id}' was not found in run {segments[2]}."
                            )
                        result = dict(item["result"])
                        result.setdefault("run", {"id": item["run_id"]})
                        result.setdefault("provider", {"id": item["provider_id"]})
                        result.setdefault("answer_artifact", {"answers_sha256": item["answers_sha256"]})
                        evaluations.append(result)
                summary = summarize_judge_ensemble(evaluations)
                self._json(200, {"ok": True, **summary})
                return
            if len(segments) == 4 and segments[3] == "evaluation-workflow":
                provider_id = query.get("provider_id", [None])[0]
                if not provider_id:
                    raise ConfigError("provider_id query parameter is required.")
                answers_sha256 = query.get("answers_sha256", [None])[0]
                with RunStore(self.server.workspace) as store:
                    payload = build_evaluation_workflow(
                        store, self.server.workspace, segments[2],
                        provider_id=provider_id, answers_sha256=answers_sha256,
                    )
                self._json(200, payload)
                return
            run_id = segments[2]
            if len(segments) == 3:
                with RunStore(self.server.workspace) as store:
                    detail = build_run_detail(
                        store,
                        self.server.workspace,
                        run_id,
                        include_queries=True,
                        include_query_hits=False,
                        include_raw=False,
                    )
                self._json(200, {"ok": True, **detail})
                return
            if len(segments) == 5 and segments[3] == "queries":
                with RunStore(self.server.workspace) as store:
                    record, bundle = get_run_context(store, self.server.workspace, run_id)
                    detail = build_query_detail(
                        record, bundle, store.items(run_id), segments[4], include_raw=True
                    )
                self._json(200, {"ok": True, "run_id": run_id, **detail})
                return
            if len(segments) == 4 and segments[3] == "threshold-sensitivity":
                raw_thresholds = query.get("thresholds", [None])[0]
                thresholds: list[int] | None = None
                if raw_thresholds:
                    try:
                        thresholds = [int(part.strip()) for part in raw_thresholds.split(",") if part.strip()]
                    except ValueError:
                        raise Abort(
                            400,
                            "INVALID_PARAMETER",
                            "thresholds must be comma-separated positive integers.",
                        ) from None
                    if not thresholds or any(value < 1 for value in thresholds):
                        raise Abort(
                            400,
                            "INVALID_PARAMETER",
                            "thresholds must be comma-separated positive integers.",
                        )
                with RunStore(self.server.workspace) as store:
                    sensitivity = build_threshold_sensitivity(
                        store, self.server.workspace, run_id, thresholds=thresholds
                    )
                self._json(200, {"ok": True, **sensitivity})
                return
            if len(segments) == 4 and segments[3] == "report":
                self._get_report(run_id, query)
                return
            if len(segments) == 4 and segments[3] == "answer-evaluations":
                with RunStore(self.server.workspace) as store:
                    store.require_run(run_id)
                    evaluations = store.list_answer_evaluations(run_id)
                self._json(200, {"ok": True, "run_id": run_id, "evaluations": evaluations})
                return
            if len(segments) == 4 and segments[3] == "judge-evaluations":
                with RunStore(self.server.workspace) as store:
                    store.require_run(run_id)
                    evaluations = store.list_judge_evaluations(run_id)
                self._json(200, {"ok": True, "run_id": run_id, "evaluations": evaluations})
                return
        if len(segments) == 3 and segments[:2] == ["api", "jobs"]:
            job = self.server.jobs.get(segments[2])
            if job is None:
                raise NotFoundError(f"Job not found: {segments[2]}")
            job["progress"] = None
            with RunStore(self.server.workspace) as store:
                run = store.get_run(job["run_id"])
                if run:
                    job["progress"] = store.progress(job["run_id"])
            self._json(200, {"ok": True, "job": job})
            return
        if len(segments) == 3 and segments[:2] == ["api", "answer-evaluations"]:
            with RunStore(self.server.workspace) as store:
                evaluation = store.get_answer_evaluation(segments[2])
            if evaluation is None:
                raise NotFoundError(f"Answer evaluation not found: {segments[2]}")
            self._json(200, {"ok": True, "evaluation": evaluation})
            return
        if len(segments) == 3 and segments[:2] == ["api", "judge-evaluations"]:
            with RunStore(self.server.workspace) as store:
                evaluation = store.get_judge_evaluation(segments[2])
            if evaluation is None:
                raise NotFoundError(f"Judge evaluation not found: {segments[2]}")
            self._json(200, {"ok": True, "evaluation": evaluation})
            return
        if segments == ["api", "compare"]:
            self._get_compare(query)
            return
        raise NotFoundError("API route not found.")

    def _get_dataset_history(self, dataset_id: str, query: dict[str, list[str]]) -> None:
        store = DatasetStore(self.server.workspace)
        requested_version = query.get("version", [None])[0]
        current = store.resolve_manifest(dataset_id, requested_version)
        revisions = store.list_history(dataset_id, current.version)
        self._json(
            200,
            {
                "ok": True,
                "dataset_id": current.id,
                "version": current.version,
                "current_sha256": current.content_sha256,
                "revisions": [revision.model_dump(mode="json") for revision in revisions],
            },
        )

    def _get_dataset_review_queue(self, dataset_id: str, query: dict[str, list[str]]) -> None:
        version = query.get("version", [None])[0]
        include = (query.get("include_resolved", ["false"])[0] or "false").lower()
        if include not in {"true", "false", "1", "0"}:
            raise ConfigError("include_resolved must be true or false.")
        bundle = DatasetStore(self.server.workspace).load(dataset_id, version)
        with RunStore(self.server.workspace) as store:
            payload = build_review_queue(
                store, bundle, include_resolved=include in {"true", "1"}
            )
        self._json(200, payload)

    def _get_dataset_review_history(self, dataset_id: str, query: dict[str, list[str]]) -> None:
        version = query.get("version", [None])[0]
        bundle = DatasetStore(self.server.workspace).load(dataset_id, version)
        with RunStore(self.server.workspace) as store:
            reviews = review_history(store, bundle)
        self._json(
            200,
            {
                "ok": True,
                "dataset_id": bundle.manifest.id,
                "version": bundle.manifest.version,
                "reviews": [review.model_dump(mode="json") for review in reviews],
            },
        )

    def _get_dataset(self, dataset_id: str, query: dict[str, list[str]]) -> None:
        version = query.get("version", [None])[0]
        revision = query.get("revision", [None])[0]
        store = DatasetStore(self.server.workspace)
        if revision:
            current = store.resolve_manifest(dataset_id, version)
            bundle = store.load_history(dataset_id, current.version, revision)
        else:
            bundle = store.load(dataset_id, version)
        validation = validate_bundle(bundle)
        documents_by_id = {document.id: document for document in bundle.documents}
        relevant_by_query: dict[str, list[dict[str, Any]]] = {}
        for judgment in bundle.judgments:
            document = documents_by_id.get(judgment.document_id)
            relevant_by_query.setdefault(judgment.query_id, []).append(
                {
                    "document_id": judgment.document_id,
                    "grade": judgment.grade,
                    "rationale": judgment.rationale,
                    "title": document.title if document else judgment.document_id,
                }
            )
        queries = []
        for item in bundle.queries:
            payload = item.model_dump(mode="json")
            payload["relevant_documents"] = sorted(
                relevant_by_query.get(item.id, []), key=lambda row: (-row["grade"], row["document_id"])
            )
            queries.append(payload)
        from .datasets import dataset_stats

        self._json(
            200,
            {
                "ok": True,
                "manifest": bundle.manifest.model_dump(mode="json"),
                "stats": dataset_stats(bundle),
                "validation": validation.model_dump(mode="json"),
                "queries": queries,
                "documents": [document.model_dump(mode="json") for document in bundle.documents],
                "judgments": [judgment.model_dump(mode="json") for judgment in bundle.judgments],
            },
        )

    def _download_dataset_json(self, dataset_id: str, query: dict[str, list[str]]) -> None:
        format_name = (query.get("format", ["json"])[0] or "json").lower()
        if format_name != "json":
            raise Abort(
                400,
                "UNSUPPORTED_DATASET_EXPORT_FORMAT",
                "The API dataset download supports format=json only. Use the CLI `datasets export` for "
                "jsonl, beir, csv or parquet.",
            )
        version = query.get("version", [None])[0]
        revision = query.get("revision", [None])[0]
        store = DatasetStore(self.server.workspace)
        if revision:
            current = store.resolve_manifest(dataset_id, version)
            bundle = store.load_history(dataset_id, current.version, revision)
            filename = f"{bundle.manifest.id}-{bundle.manifest.version}-{revision[:12]}.dataset.json"
        else:
            bundle = store.load(dataset_id, version)
            filename = f"{bundle.manifest.id}-{bundle.manifest.version}.dataset.json"
        body = (
            json.dumps(bundle.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n"
        ).encode("utf-8")
        self._send_bytes(
            200,
            body,
            "application/json; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    def _get_compare(self, query: dict[str, list[str]]) -> None:
        required = ("left_run", "left_provider", "right_run", "right_provider")
        missing = [key for key in required if not query.get(key, [""])[0]]
        if missing:
            raise Abort(400, "MISSING_PARAMETER", "Missing query parameter(s): " + ", ".join(missing))
        cluster_by = (query.get("cluster_by") or [""])[0].strip() or None
        if cluster_by is not None and cluster_by != "category":
            raise Abort(
                400,
                "INVALID_PARAMETER",
                "cluster_by currently supports only 'category' (dataset query category).",
            )
        equivalence_margin: float | None = None
        raw_equivalence_margin = (query.get("equivalence_margin") or [""])[0].strip()
        if raw_equivalence_margin:
            try:
                equivalence_margin = float(raw_equivalence_margin)
            except ValueError:
                equivalence_margin = float("nan")
            if not math.isfinite(equivalence_margin) or equivalence_margin <= 0:
                raise Abort(
                    400,
                    "INVALID_PARAMETER",
                    "equivalence_margin must be a positive finite number in original metric units.",
                )
        with RunStore(self.server.workspace) as store:
            comparison = compare_runs(
                store,
                self.server.workspace,
                left_run_id=query["left_run"][0],
                left_provider_id=query["left_provider"][0],
                right_run_id=query["right_run"][0],
                right_provider_id=query["right_provider"][0],
                power_simulation=(query.get("power_simulation") or ["0"])[0].strip().lower()
                in {"1", "true", "yes"},
                equivalence_margin=equivalence_margin,
                cluster_by=cluster_by,
            )
        gate_metric = (query.get("gate_metric") or [""])[0].strip()
        max_drop_text = (query.get("max_drop") or [""])[0].strip()
        if max_drop_text and not gate_metric:
            raise Abort(400, "INVALID_PARAMETER", "gate_metric is required when max_drop is supplied.")
        if gate_metric:
            if max_drop_text:
                try:
                    max_drop = float(max_drop_text)
                except ValueError:
                    raise Abort(
                        400, "INVALID_PARAMETER", "max_drop must be a finite number between 0 and 1."
                    ) from None
            else:
                max_drop = 0.02
            try:
                comparison["regression_gate"] = regression_gate(comparison, gate_metric, max_drop)
            except ConfigError as exc:
                raise Abort(400, "INVALID_PARAMETER", str(exc)) from exc
        self._json(200, {"ok": True, **comparison})

    def _get_report(self, run_id: str, query: dict[str, list[str]]) -> None:
        format_name = (query.get("format", ["html"])[0] or "html").lower()
        if format_name not in SUPPORTED_REPORT_FORMATS:
            raise Abort(
                400,
                "UNSUPPORTED_REPORT_FORMAT",
                "format must be one of: " + ", ".join(SUPPORTED_REPORT_FORMATS),
            )
        with RunStore(self.server.workspace) as store:
            detail = build_run_detail(
                store,
                self.server.workspace,
                run_id,
                include_queries=True,
                include_query_hits=True,
                include_raw=False,
                include_threshold_sensitivity=True,
            )
            attach_evaluation_supplement(
                detail,
                answer_evaluations=store.list_answer_evaluations(run_id),
                judge_evaluations=store.list_judge_evaluations(run_id),
            )
        if format_name in {"html", "json", "md", "markdown", "csv"}:
            extension = "md" if format_name in {"md", "markdown"} else format_name
            content_type = {
                "html": "text/html; charset=utf-8",
                "json": "application/json; charset=utf-8",
                "md": "text/markdown; charset=utf-8",
                "csv": "text/csv; charset=utf-8",
            }[extension]
            factory = {"html": iter_html_report, "json": iter_json_report, "md": iter_markdown_report, "csv": iter_csv_report}[extension]
            # Render once into a bounded temporary file: this gives an exact
            # Content-Length without building the report twice or holding the
            # whole export plus its encoded copy in memory.
            with tempfile.SpooledTemporaryFile(max_size=MAX_REPORT_BYTES, mode="w+b") as export_file:
                content_length = 0
                for part in factory(detail):
                    encoded = part.encode("utf-8")
                    content_length += len(encoded)
                    if content_length > MAX_REPORT_BYTES:
                        raise Abort(
                            413,
                            "REPORT_TOO_LARGE",
                            f"Rendered report is {content_length} bytes, above the HTTP download limit of {MAX_REPORT_BYTES} bytes. "
                            "Use the CLI report command to write the export directly to disk.",
                        )
                    export_file.write(encoded)
                export_file.seek(0)
                self._send_response_headers(
                    200,
                    content_type,
                    content_length,
                    headers={"Content-Disposition": f'inline; filename="{run_id}-report.{extension}"'},
                    cache_control="no-store",
                )
                if self.command != "HEAD":
                    with contextlib.suppress(BrokenPipeError, ConnectionResetError):
                        while True:
                            chunk = export_file.read(65_536)
                            if not chunk:
                                break
                            self.wfile.write(chunk)
            return
        content = render_report(detail, format_name)
        content_length = _utf8_length(content)
        if content_length > MAX_REPORT_BYTES:
            raise Abort(
                413,
                "REPORT_TOO_LARGE",
                f"Rendered report is {content_length} bytes, above the HTTP download limit of {MAX_REPORT_BYTES} bytes. "
                "Use the CLI report command to write the export directly to disk.",
            )
        extension = REPORT_FILENAMES.get(format_name, format_name)
        content_type = {
            "html": "text/html; charset=utf-8",
            "md": "text/markdown; charset=utf-8",
            "json": "application/json; charset=utf-8",
            "csv": "text/csv; charset=utf-8",
        }[extension]
        filename = f"{run_id}-report.{extension}"
        self._send_text(
            200,
            content,
            content_type,
            headers={"Content-Disposition": f'inline; filename="{filename}"'},
        )

    def _dispatch_post(self, path: str, payload: dict[str, Any]) -> None:
        segments = [unquote(segment) for segment in path.rstrip("/").split("/") if segment]
        workspace = self.server.workspace
        if segments == ["api", "workspace", "initialize"]:
            self._initialize_workspace(payload)
            return
        if not workspace.database_path.exists():
            raise Abort(
                409,
                "WORKSPACE_NOT_INITIALIZED",
                "This workspace has not been initialized. Open the app setup screen or run "
                "`copilot-rag-benchmark init` first.",
            )
        if segments == ["api", "workspace", "demo-dataset"]:
            self._create_demo_dataset(payload)
            return
        if segments == ["api", "datasets", "generate"]:
            self._generate_synthetic_dataset(payload)
            return
        if segments == ["api", "datasets", "import"]:
            self._import_dataset_bundle(payload)
            return
        if len(segments) == 4 and segments[:2] == ["api", "datasets"] and segments[3] == "reviews":
            self._create_dataset_review(segments[2], payload)
            return
        if len(segments) == 4 and segments[:2] == ["api", "judge-evaluations"] and segments[3] == "overrides":
            self._create_judge_override(segments[2], payload)
            return
        if len(segments) == 4 and segments[:2] == ["api", "llm-requests"] and segments[3] == "cancel":
            self._cancel_llm_request(segments[2])
            return
        if segments == ["api", "benchmarks", "preflight"]:
            bundle = _load_bundle(payload, workspace)
            config = build_config_from_payload(payload, bundle=bundle, workspace=workspace)
            preflight = preflight_config(config, workspace=workspace, bundle=bundle)
            self._json(
                200,
                {
                    "ok": True,
                    "preflight": preflight,
                    "dataset": {
                        "id": bundle.manifest.id,
                        "version": bundle.manifest.version,
                        "name": bundle.manifest.name,
                        "synthetic": bundle.manifest.synthetic,
                        "sha256": config.dataset_sha256,
                    },
                    "advisories": _readiness_advisories(config),
                },
            )
            return
        if segments == ["api", "benchmarks"]:
            bundle = _load_bundle(payload, workspace)
            config = build_config_from_payload(payload, bundle=bundle, workspace=workspace)
            with RunStore(workspace) as store:
                record = create_run(store, workspace=workspace, bundle=bundle, config=config)
                try:
                    job = self.server.jobs.submit(record.id)
                except ConflictError:
                    # Queue pressure must not leave a run with no worker to execute it.
                    cancel_run(store, record.id)
                    store.delete_run(record.id)
                    raise
            self._json(
                202,
                {
                    "ok": True,
                    "run_id": record.id,
                    "job_id": job["job_id"],
                    "status": job["status"],
                    "run_status": record.status,
                },
            )
            return
        if len(segments) == 4 and segments[:2] == ["api", "runs"] and segments[3] == "retry-failed":
            self._retry_failed_run(segments[2], payload)
            return
        if (
            len(segments) == 4
            and segments[:2] == ["api", "runs"]
            and segments[3] in {"pause", "cancel", "resume"}
        ):
            self._control_run(segments[2], segments[3])
            return
        if len(segments) == 4 and segments[:2] == ["api", "runs"] and segments[3] == "answer-evaluations":
            self._create_answer_evaluation(segments[2], payload)
            return
        if len(segments) == 4 and segments[:2] == ["api", "runs"] and segments[3] == "extractive-answers":
            self._create_extractive_answers(segments[2], payload)
            return
        if len(segments) == 4 and segments[:2] == ["api", "runs"] and segments[3] == "llm-answers":
            self._create_llm_answers(segments[2], payload)
            return
        if len(segments) == 4 and segments[:2] == ["api", "runs"] and segments[3] == "judge-evaluations":
            self._create_judge_evaluation(segments[2], payload)
            return
        raise NotFoundError("API route not found.")

    def _initialize_workspace(self, payload: dict[str, Any]) -> None:
        unknown = sorted(set(payload) - {"seed_demo", "seed"})
        if unknown:
            raise Abort(
                400, "INVALID_WORKSPACE_REQUEST", f"Unknown workspace setup field(s): {', '.join(unknown)}."
            )
        seed_demo = payload.get("seed_demo", True)
        if not isinstance(seed_demo, bool):
            raise Abort(400, "INVALID_WORKSPACE_REQUEST", "seed_demo must be a boolean.")
        seed = payload.get("seed", 20260717)
        if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed <= 2_147_483_647:
            raise Abort(400, "INVALID_WORKSPACE_REQUEST", "seed must be an integer from 0 to 2147483647.")
        workspace = self.server.workspace
        with self.server._setup_lock:
            if workspace.database_path.exists():
                self._json(
                    200,
                    {
                        "ok": True,
                        "workspace": str(workspace.root),
                        "initialized": True,
                        "already_initialized": True,
                        "was_existing": True,
                    },
                )
                return
            result = bootstrap_workspace(workspace, seed_demo=seed_demo, seed=seed)
            result["already_initialized"] = False
            self._json(200, result)

    def _create_demo_dataset(self, payload: dict[str, Any]) -> None:
        unknown = sorted(set(payload) - {"seed"})
        if unknown:
            raise Abort(
                400, "INVALID_WORKSPACE_REQUEST", f"Unknown workspace demo field(s): {', '.join(unknown)}."
            )
        seed = payload.get("seed", 20260717)
        if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed <= 2_147_483_647:
            raise Abort(400, "INVALID_WORKSPACE_REQUEST", "seed must be an integer from 0 to 2147483647.")
        with self.server._setup_lock:
            result = seed_demo_dataset(self.server.workspace, seed=seed)
        self._json(200, {"ok": True, **result})

    def _generate_synthetic_dataset(self, payload: dict[str, Any]) -> None:
        allowed = {"seed", "dataset_id", "version", "replace", "include_advanced"}
        unknown = sorted(set(payload) - allowed)
        if unknown:
            raise ConfigError(f"Unknown synthetic dataset field(s): {', '.join(unknown)}.")
        seed = payload.get("seed", 20260717)
        if isinstance(seed, bool) or not isinstance(seed, int) or not 0 <= seed <= 2_147_483_647:
            raise ConfigError("seed must be an integer from 0 to 2147483647.")
        dataset_id = payload.get("dataset_id", "synthetic-enterprise")
        if not isinstance(dataset_id, str) or not dataset_id:
            raise ConfigError("dataset_id must be a non-empty string.")
        version = payload.get("version", "1.0.0")
        if not isinstance(version, str) or not version:
            raise ConfigError("version must be a non-empty string.")
        replace = payload.get("replace", False)
        if not isinstance(replace, bool):
            raise ConfigError("replace must be a boolean.")
        include_advanced = payload.get("include_advanced", False)
        if not isinstance(include_advanced, bool):
            raise ConfigError("include_advanced must be a boolean.")
        from .synthetic import generate_synthetic_dataset

        try:
            bundle = generate_synthetic_dataset(
                seed=seed,
                dataset_id=dataset_id,
                version=version,
                include_advanced=include_advanced,
            )
        except ValidationError as exc:
            first = exc.errors()[0]
            location = ".".join(str(part) for part in first.get("loc", ())) or "<root>"
            raise ConfigError(
                f"Invalid synthetic dataset settings at {location}: {first.get('msg', 'invalid')}"
            ) from exc
        manifest = DatasetStore(self.server.workspace).save(bundle, replace=replace)
        self._json(
            201,
            {
                "ok": True,
                "dataset": f"{manifest.id}@{manifest.version}",
                "dataset_id": manifest.id,
                "version": manifest.version,
                "name": manifest.name,
                "synthetic": True,
                "include_advanced": include_advanced,
                "seed": seed,
                "documents": len(bundle.documents),
                "queries": len(bundle.queries),
                "judgments": len(bundle.judgments),
                "content_sha256": manifest.content_sha256,
                "replaced": replace,
                "warning": "Synthetic data is not evidence of real enterprise or vendor performance.",
            },
        )

    def _import_dataset_bundle(self, payload: dict[str, Any]) -> None:
        allowed = {"dataset", "replace"}
        unknown = sorted(set(payload) - allowed)
        if unknown:
            raise ConfigError(f"Unknown dataset import field(s): {', '.join(unknown)}.")
        raw = payload.get("dataset")
        if not isinstance(raw, dict):
            raise ConfigError("dataset must be a full JSON dataset bundle object (manifest, documents, queries, judgments).")
        replace = payload.get("replace", False)
        if not isinstance(replace, bool):
            raise ConfigError("replace must be a boolean.")
        try:
            bundle = DatasetBundle.model_validate(raw)
        except ValidationError as exc:
            first = exc.errors()[0] if exc.errors() else {}
            parts = [str(part) for part in first.get("loc", ())]
            location = ".".join(parts) or "<root>"
            raise ConfigError(f"Invalid dataset bundle at {location}: {first.get('msg', 'invalid dataset')}") from exc
        report = validate_bundle(bundle)
        if not report.valid:
            errors = [issue for issue in report.issues if issue.severity == "error"]
            first_issue = errors[0] if errors else None
            detail = f"{first_issue.code}: {first_issue.message}" if first_issue else "one or more validation errors"
            raise DatasetValidationError(f"Imported dataset failed validation: {detail}")
        manifest = DatasetStore(self.server.workspace).save(bundle, replace=replace)
        self._json(
            201,
            {
                "ok": True,
                "dataset": f"{manifest.id}@{manifest.version}",
                "dataset_id": manifest.id,
                "version": manifest.version,
                "name": manifest.name,
                "synthetic": manifest.synthetic,
                "documents": len(bundle.documents),
                "queries": len(bundle.queries),
                "judgments": len(bundle.judgments),
                "content_sha256": manifest.content_sha256,
                "replaced": replace,
            },
        )

    def _create_answer_evaluation(self, run_id: str, payload: dict[str, Any]) -> None:
        provider_id = payload.get("provider_id")
        if not isinstance(provider_id, str) or not provider_id.strip():
            raise ConfigError("provider_id is required and must be a non-empty string.")
        allow_partial = payload.get("allow_partial", False)
        if not isinstance(allow_partial, bool):
            raise ConfigError("allow_partial must be a boolean.")
        document = validate_answer_artifact_payload(payload.get("answers"))
        with RunStore(self.server.workspace) as store:
            evaluated = evaluate_answers_for_run(
                store=store,
                workspace=self.server.workspace,
                run_id=run_id,
                provider_id=provider_id.strip(),
                answer_document=document,
                allow_partial=allow_partial,
            )
            saved = store.save_answer_evaluation(
                run_id=run_id, provider_id=provider_id.strip(), result=evaluated
            )
        self._json(201, {"ok": True, "evaluation": saved})

    def _create_dataset_review(self, dataset_id: str, payload: dict[str, Any]) -> None:
        allowed = {
            "version",
            "target_type",
            "query_id",
            "document_id",
            "action",
            "reviewer",
            "note",
            "after",
        }
        unknown = sorted(set(payload) - allowed)
        if unknown:
            raise ConfigError(f"Unknown dataset review field(s): {', '.join(unknown)}.")
        for key in ("target_type", "query_id", "action", "reviewer"):
            if not isinstance(payload.get(key), str) or not payload[key].strip():
                raise ConfigError(f"{key} is required and must be a non-empty string.")
        version = payload.get("version")
        if version is not None and not isinstance(version, str):
            raise ConfigError("version must be a string when supplied.")
        document_id = payload.get("document_id")
        if document_id is not None and not isinstance(document_id, str):
            raise ConfigError("document_id must be a string when supplied.")
        note = payload.get("note", "")
        if not isinstance(note, str):
            raise ConfigError("note must be a string.")
        after = payload.get("after")
        if after is not None and not isinstance(after, dict):
            raise ConfigError("after must be a JSON object for edit actions.")
        bundle = DatasetStore(self.server.workspace).load(dataset_id, version)
        with RunStore(self.server.workspace) as store:
            review = record_annotation_review(
                store,
                bundle,
                target_type=payload["target_type"].strip(),
                query_id=payload["query_id"].strip(),
                document_id=document_id,
                action=payload["action"].strip(),
                reviewer=payload["reviewer"],
                note=note,
                after=after,
            )
            queue = build_review_queue(store, bundle)
        self._json(201, {"ok": True, "review": review.model_dump(mode="json"), "counts": queue["counts"]})

    def _create_judge_override(self, evaluation_id: str, payload: dict[str, Any]) -> None:
        allowed = {"query_id", "reviewer", "decision", "rationale", "faithfulness", "answer_relevance"}
        unknown = sorted(set(payload) - allowed)
        if unknown:
            raise ConfigError(f"Unknown judge override field(s): {', '.join(unknown)}.")
        for key in ("query_id", "reviewer", "decision", "rationale"):
            if not isinstance(payload.get(key), str) or not payload[key].strip():
                raise ConfigError(f"{key} is required and must be a non-empty string.")
        with RunStore(self.server.workspace) as store:
            override = record_judge_override(
                store,
                evaluation_id,
                query_id=payload["query_id"].strip(),
                reviewer=payload["reviewer"],
                decision=payload["decision"].strip(),
                rationale=payload["rationale"],
                faithfulness=payload.get("faithfulness"),
                answer_relevance=payload.get("answer_relevance"),
            )
            report = judge_override_report(store, evaluation_id)
        effective = next((q for q in report["queries"] if q["query_id"] == override.query_id), None)
        self._json(
            201,
            {"ok": True, "override": override.model_dump(mode="json"), "effective": effective},
        )

    def _create_extractive_answers(self, run_id: str, payload: dict[str, Any]) -> None:
        provider_id = payload.get("provider_id")
        if not isinstance(provider_id, str) or not provider_id.strip():
            raise ConfigError("provider_id is required and must be a non-empty string.")
        allow_partial = payload.get("allow_partial", False)
        if not isinstance(allow_partial, bool):
            raise ConfigError("allow_partial must be a boolean.")
        max_claims = payload.get("max_claims", EXTRACTIVE_ANSWER_DEFAULTS["max_claims"])
        if isinstance(max_claims, bool) or not isinstance(max_claims, int) or not 1 <= max_claims <= 5:
            raise ConfigError("max_claims must be an integer between 1 and 5.")
        max_quote_chars = payload.get("max_quote_chars", EXTRACTIVE_ANSWER_DEFAULTS["max_quote_chars"])
        if (
            isinstance(max_quote_chars, bool)
            or not isinstance(max_quote_chars, int)
            or not 20 <= max_quote_chars <= 2000
        ):
            raise ConfigError("max_quote_chars must be an integer between 20 and 2000.")
        with RunStore(self.server.workspace) as store:
            generated = generate_extractive_answers_for_run(
                store=store,
                workspace=self.server.workspace,
                run_id=run_id,
                provider_id=provider_id.strip(),
                max_claims=max_claims,
                max_quote_chars=max_quote_chars,
                allow_partial=allow_partial,
            )
        # Generation is deterministic and stateless: no generation record is stored.
        self._json(200, {"ok": True, **generated})

    def _create_llm_answers(self, run_id: str, payload: dict[str, Any]) -> None:
        allowed = {
            "provider_id",
            "endpoint",
            "model",
            "temperature",
            "top_p",
            "max_tokens",
            "seed",
            "timeout_seconds",
            "max_context_chars",
            "max_chars_per_evidence",
            "allow_content_upload",
            "request_id",
        }
        unknown = sorted(set(payload) - allowed)
        if unknown:
            raise ConfigError(f"Unknown LLM answer-generation field(s): {', '.join(unknown)}.")
        provider_id = payload.get("provider_id")
        if not isinstance(provider_id, str) or not provider_id.strip():
            raise ConfigError("provider_id is required and must be a non-empty string.")
        allow_content_upload = payload.get("allow_content_upload", False)
        if not isinstance(allow_content_upload, bool):
            raise ConfigError("allow_content_upload must be a boolean.")
        if not allow_content_upload:
            raise ConfigError(
                "Explicit consent is required before question/evidence content can be sent to an answer generator. "
                "Set allow_content_upload=true only after reviewing the endpoint's data policies."
            )
        request_id = payload.get("request_id")
        if request_id is not None and not isinstance(request_id, str):
            raise ConfigError("request_id must be a string when supplied.")
        candidate: dict[str, Any] = {"endpoint": payload.get("endpoint"), "model": payload.get("model")}
        for key in allowed - {"provider_id", "endpoint", "model", "allow_content_upload", "request_id"}:
            if key in payload:
                candidate[key] = payload[key]
        try:
            config = LLMGenerationConfig.model_validate(candidate, strict=True)
        except ValidationError as exc:
            first = exc.errors()[0]
            location = ".".join(str(part) for part in first.get("loc", ())) or "<root>"
            raise ConfigError(
                f"Invalid LLM answer-generation configuration at {location}: {first.get('msg', 'invalid')}"
            ) from exc
        # Only the fixed server environment variable is read; a request cannot select which secret to use.
        api_key = os.environ.get("COPILOT_RAG_GENERATION_API_KEY") or None
        token = self.server.llm_requests.start(request_id) if request_id else None
        try:
            try:
                with cancellation_scope(token), RunStore(self.server.workspace) as store:
                    generated = generate_llm_answers_for_run(
                        store=store,
                        workspace=self.server.workspace,
                        run_id=run_id,
                        provider_id=provider_id.strip(),
                        config=config,
                        consent_to_send_content=True,
                        api_key=api_key,
                    )
                if token is not None and token.cancelled:
                    raise Abort(409, "LLM_REQUEST_CANCELLED", "The LLM request was cancelled before completion.")
            except (LLMGenerationCallError, LLMGenerationOutputError) as exc:
                if token is not None and token.cancelled:
                    raise Abort(409, "LLM_REQUEST_CANCELLED", "The LLM request was cancelled before completion.") from exc
                raise Abort(502, exc.code, exc.message) from exc
        finally:
            if request_id:
                self.server.llm_requests.finish(request_id)
        # Generation is stateless: no generation record or evaluation is stored.
        self._json(
            200,
            {
                "ok": True,
                "api_key_used": bool(api_key and not is_loopback_endpoint(config.endpoint)),
                **generated,
            },
        )

    def _create_judge_evaluation(self, run_id: str, payload: dict[str, Any]) -> None:
        allowed = {
            "provider_id",
            "answers",
            "endpoint",
            "model",
            "temperature",
            "top_p",
            "max_tokens",
            "seed",
            "repeats",
            "timeout_seconds",
            "max_context_chars",
            "max_chars_per_evidence",
            "prompt_variant",
            "answer_order",
            "evidence_order",
            "bootstrap_samples",
            "allow_content_upload",
            "request_id",
        }
        unknown = sorted(set(payload) - allowed)
        if unknown:
            raise ConfigError(f"Unknown judge evaluation field(s): {', '.join(unknown)}.")
        provider_id = payload.get("provider_id")
        if not isinstance(provider_id, str) or not provider_id.strip():
            raise ConfigError("provider_id is required and must be a non-empty string.")
        allow_content_upload = payload.get("allow_content_upload", False)
        if not isinstance(allow_content_upload, bool):
            raise ConfigError("allow_content_upload must be a boolean.")
        request_id = payload.get("request_id")
        if request_id is not None and not isinstance(request_id, str):
            raise ConfigError("request_id must be a string when supplied.")
        if not allow_content_upload:
            raise ConfigError(
                "Explicit consent is required before answer content can be sent to a judge endpoint. "
                "Set allow_content_upload=true only after reviewing the endpoint's data policies."
            )
        candidate = {"endpoint": payload.get("endpoint"), "model": payload.get("model")}
        for key in allowed - {
            "provider_id",
            "answers",
            "request_id",
            "endpoint",
            "model",
            "bootstrap_samples",
            "allow_content_upload",
        }:
            if key in payload:
                candidate[key] = payload[key]
        try:
            config = JudgeModelConfig.model_validate(candidate, strict=True)
        except ValidationError as exc:
            first = exc.errors()[0]
            location = ".".join(str(part) for part in first.get("loc", ())) or "<root>"
            raise ConfigError(
                f"Invalid judge evaluation configuration at {location}: {first.get('msg', 'invalid')}"
            ) from exc
        bootstrap_samples = payload.get("bootstrap_samples")
        answer_order = payload.get("answer_order", "original")
        evidence_order = payload.get("evidence_order", "ranked")
        if answer_order not in {"original", "reversed"}:
            raise ConfigError("answer_order must be 'original' or 'reversed'.")
        if evidence_order not in {"ranked", "reversed"}:
            raise ConfigError("evidence_order must be 'ranked' or 'reversed'.")
        if bootstrap_samples is not None and (
            isinstance(bootstrap_samples, bool)
            or not isinstance(bootstrap_samples, int)
            or not 0 <= bootstrap_samples <= 20000
        ):
            raise ConfigError("bootstrap_samples must be an integer from 0 to 20000 or null.")
        document = validate_answer_artifact_payload(payload.get("answers"))
        # Only the fixed server environment variable is read; a request cannot select which secret to use.
        api_key = os.environ.get("COPILOT_RAG_JUDGE_API_KEY") or None
        token = self.server.llm_requests.start(request_id) if request_id else None
        try:
            try:
                with cancellation_scope(token), RunStore(self.server.workspace) as store:
                    evaluated = judge_answers_for_run(
                        store=store,
                        workspace=self.server.workspace,
                        run_id=run_id,
                        provider_id=provider_id.strip(),
                        answer_document=document,
                        config=config,
                        consent_to_send_content=True,
                        api_key=api_key,
                        bootstrap_samples=bootstrap_samples,
                        answer_order=answer_order,
                        evidence_order=evidence_order,
                    )
                    if token is not None and token.cancelled:
                        raise Abort(409, "LLM_REQUEST_CANCELLED", "The judge request was cancelled before completion.")
                    saved = store.save_judge_evaluation(
                        run_id=run_id, provider_id=provider_id.strip(), result=evaluated
                    )
            except Abort:
                raise
            except Exception as exc:
                if token is not None and token.cancelled:
                    raise Abort(409, "LLM_REQUEST_CANCELLED", "The judge request was cancelled before completion.") from exc
                raise
        finally:
            if request_id:
                self.server.llm_requests.finish(request_id)
        self._json(201, {"ok": True, "evaluation": saved})

    def _cancel_llm_request(self, request_id: str) -> None:
        cancelled = self.server.llm_requests.cancel(request_id)
        self._json(200, {"ok": True, "request_id": request_id, "cancel_requested": cancelled})

    def _retry_failed_run(self, run_id: str, payload: dict[str, Any]) -> None:
        unknown = sorted(set(payload) - {"name"})
        if unknown:
            raise Abort(400, "UNKNOWN_RETRY_FIELD", f"Unknown retry request field(s): {', '.join(unknown)}.")
        name = payload.get("name")
        if name is not None and not isinstance(name, str):
            raise Abort(400, "INVALID_RETRY_NAME", "Retry run name must be a string.")
        workspace = self.server.workspace
        jobs = self.server.jobs
        with RunStore(workspace) as store:
            record, failed_query_ids = create_retry_failed_run(
                store, workspace=workspace, run_id=run_id, name=name
            )
            try:
                job = jobs.submit(record.id)
            except ConflictError:
                # Do not leave an unscheduled pending duplicate if the queue is full.
                cancel_run(store, record.id)
                store.delete_run(record.id)
                raise
        self._json(
            202,
            {
                "ok": True,
                "run_id": record.id,
                "source_run_id": run_id,
                "job_id": job["job_id"],
                "status": job["status"],
                "run_status": record.status,
                "query_ids": failed_query_ids,
                "query_count": len(failed_query_ids),
                "provider_calls": len(failed_query_ids) * len(record.config.providers),
            },
        )

    def _control_run(self, run_id: str, action: str) -> None:
        workspace = self.server.workspace
        jobs = self.server.jobs
        with RunStore(workspace) as store:
            if action == "pause":
                record = pause_run(store, run_id)
                self._json(200, {"ok": True, "run_id": run_id, "status": record.status})
                return
            if action == "cancel":
                record = cancel_run(store, run_id)
                self._json(200, {"ok": True, "run_id": run_id, "status": record.status})
                return
            # resume
            record = store.require_run(run_id)
            if record.status in TERMINAL_RUN_STATUSES:
                raise RunStateError(f"Run {run_id} is terminal ({record.status}); create a new run instead.")
            if jobs.active_for(run_id):
                raise ConflictError(f"Run {run_id} already has an active job.")
            job = jobs.submit(run_id)
            self._json(202, {"ok": True, "run_id": run_id, "job_id": job["job_id"], "status": job["status"]})

    # ---------- static app ----------

    def _serve_static(self, raw_path: str) -> None:
        ui_dir = self.server.ui_dir
        if ui_dir is None:
            body = (
                b"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Copilot RAG Benchmark engine</title></head>"
                b"<body><main><h1>Copilot RAG Benchmark local engine</h1>"
                b"<p>The authenticated local API is running. No UI build directory was supplied. "
                b"Pass <code>--ui-dir apps/app/dist</code> after building the Fluent UI app.</p></main></body></html>"
            )
            self._send_bytes(200, body, "text/html; charset=utf-8")
            return
        try:
            requested = unquote(raw_path).lstrip("/") or "index.html"
            if "\x00" in requested:
                self._error(404, "NOT_FOUND", "File not found.")
                return
            candidate = (ui_dir / requested).resolve()
            if ui_dir != candidate and ui_dir not in candidate.parents:
                self._error(404, "NOT_FOUND", "File not found.")
                return
            if candidate.is_dir():
                candidate = candidate / "index.html"
            if not candidate.is_file():
                # SPA routes fall back to index.html; missing static assets remain 404.
                if "." in Path(requested).name:
                    self._error(404, "NOT_FOUND", "Asset not found.")
                    return
                candidate = ui_dir / "index.html"
            if not candidate.is_file():
                self._error(404, "UI_NOT_BUILT", "The UI build directory does not contain index.html.")
                return
            body = candidate.read_bytes()
            is_html = candidate.suffix.lower() == ".html"
            content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
            if candidate.suffix == ".js":
                content_type = "text/javascript; charset=utf-8"
            elif candidate.suffix == ".css":
                content_type = "text/css; charset=utf-8"
            elif is_html:
                content_type = "text/html; charset=utf-8"
            headers: dict[str, str] = {}
            if is_html:
                headers["Content-Security-Policy"] = (
                    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                    "img-src 'self' data:; font-src 'self' data:; connect-src 'self'; object-src 'none'; "
                    "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
                )
            cache = (
                "no-cache"
                if is_html
                else ("public, max-age=31536000, immutable" if "/assets/" in raw_path else "no-cache")
            )
            self._send_bytes(200, body, content_type, headers=headers, cache_control=cache)
        except (OSError, ValueError):
            self._error(404, "NOT_FOUND", "File not found.")


def serve(
    *,
    workspace: Workspace,
    host: str = "127.0.0.1",
    port: int = 8791,
    ui_dir: str | Path | None = None,
    open_browser: bool = False,
    token: str | None = None,
) -> None:
    """Run the authenticated loopback server until interrupted."""

    if host not in LOOPBACK_HOSTS:
        raise ConfigError("The local API only binds loopback hosts (127.0.0.1, localhost, or ::1).")
    resolved_ui: Path | None = None
    if ui_dir is not None:
        resolved_ui = Path(ui_dir).expanduser().resolve()
        if not (resolved_ui / "index.html").is_file():
            raise ConfigError(
                f"UI build directory does not contain index.html: {resolved_ui}. Build apps/app first (pnpm --dir apps/app build)."
            )
    api_token = token or secrets.token_urlsafe(32)
    server = RAGBenchmarkHTTPServer((host, port), workspace=workspace, token=api_token, ui_dir=resolved_ui)
    actual_port = int(server.server_address[1])
    display_host = f"[{host}]" if ":" in host and not host.startswith("[") else host
    launch_url = f"http://{display_host}:{actual_port}/?token={api_token}"
    print("Copilot RAG Benchmark local server", flush=True)
    print(f"  Workspace: {workspace.root}", flush=True)
    print(f"  Local URL: {launch_url}", flush=True)
    if not workspace.database_path.exists():
        print("  Workspace is uninitialized · open the launch URL to create it in the browser", flush=True)
    print("  Loopback only · bearer-token protected API · press Ctrl+C to stop", flush=True)
    if open_browser:
        webbrowser.open(launch_url, new=1, autoraise=True)
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        print("\nStopping local server.", flush=True)
    finally:
        server.server_close()

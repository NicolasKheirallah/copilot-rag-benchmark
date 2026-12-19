"""Checkpointed benchmark orchestration around provider execution."""

from __future__ import annotations

import contextlib
import os
import platform
import signal
import threading
import time
from collections.abc import Callable, Mapping
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from datetime import datetime
from typing import Any

from . import __version__
from .cancellation import CancellationToken, cancellation_scope
from .comparability import collect_filter_errors, evaluate_comparability
from .datasets import content_sha256, dataset_manifest_sha256
from .errors import (
    BenchmarkError,
    ConfigError,
    ProviderRateLimitError,
    RunStateError,
)
from .metrics import (
    METRIC_IMPLEMENTATION_VERSION,
    evaluate_retrieval,
    failed_query_evaluation,
)
from .models import (
    BenchmarkRunRecord,
    DatasetBundle,
    EnvironmentSnapshot,
    ErrorRecord,
    RetrievalResponse,
    RunConfig,
)
from .providers import create_provider
from .providers.base import Provider
from .store import RunStore
from .throttling import AdaptiveProviderLimiter
from .util import new_id
from .workspace import Workspace

TERMINAL_STATUSES = {"completed", "completed_with_errors", "failed", "cancelled"}


def environment_snapshot(seed: int) -> EnvironmentSnapshot:
    git_commit = os.environ.get("COPILOT_RAG_GIT_COMMIT") or os.environ.get("GITHUB_SHA")
    if git_commit:
        git_commit = git_commit[:64]
    try:
        timezone_name: str | None = datetime.now().astimezone().tzname()
    except Exception:
        timezone_name = None
    return EnvironmentSnapshot(
        app_version=__version__,
        python_version=platform.python_version(),
        platform=platform.platform(),
        machine=platform.machine(),
        os_release=platform.release(),
        git_commit=git_commit,
        seed=seed,
        timezone=timezone_name,
    )


def build_providers(
    config: RunConfig,
    *,
    workspace: Workspace,
    bundle: DatasetBundle,
    transport: Any | None = None,
) -> dict[str, Provider]:
    providers: dict[str, Provider] = {}
    try:
        for provider_config in config.providers:
            providers[provider_config.id] = create_provider(
                provider_config,
                workspace=workspace,
                bundle=bundle,
                transport=transport,
            )
    except BaseException:
        for provider in providers.values():
            with contextlib.suppress(Exception):
                provider.close()
        raise
    return providers


def selected_queries(bundle: DatasetBundle, config: RunConfig) -> list[str]:
    available = [query.id for query in bundle.queries]
    if config.query_ids is None:
        return available
    unknown = [query_id for query_id in config.query_ids if query_id not in set(available)]
    if unknown:
        raise ConfigError(f"Run config references unknown query ids: {', '.join(unknown[:10])}")
    wanted = set(config.query_ids)
    result = [query_id for query_id in available if query_id in wanted]
    if not result:
        raise ConfigError("Run config selects no queries")
    return result


def preflight_config(
    config: RunConfig,
    *,
    workspace: Workspace,
    bundle: DatasetBundle,
    transport: Any | None = None,
    providers: Mapping[str, Provider] | None = None,
) -> dict[str, Any]:
    """Validate provider configs and return comparability plus execution counts.

    Callers that already built providers may pass them as ``providers`` to avoid
    reconstructing (and, for local retrievers, re-indexing) the same instances.
    """

    dataset_sha = content_sha256(bundle)
    if config.dataset_sha256 != dataset_sha:
        raise ConfigError("Run config dataset_sha256 does not match the frozen dataset snapshot.")
    manifest_sha = dataset_manifest_sha256(bundle)
    if config.dataset_manifest_sha256 is not None and config.dataset_manifest_sha256 != manifest_sha:
        raise ConfigError(
            "Dataset manifest/provenance changed after the run was created; refusing to reuse the run."
        )
    query_ids = selected_queries(bundle, config)
    selected_ids = set(query_ids)
    if providers is None:
        resolved_providers = build_providers(config, workspace=workspace, bundle=bundle, transport=transport)
    else:
        configured_ids = [provider_config.id for provider_config in config.providers]
        if list(providers) != configured_ids:
            raise ConfigError("Prebuilt providers must match the configured provider ids and order.")
        for provider_config in config.providers:
            if providers[provider_config.id].config != provider_config:
                raise ConfigError(
                    f"Prebuilt provider '{provider_config.id}' does not match its run configuration."
                )
        resolved_providers = dict(providers)
    try:
        provider_caps = [provider.capabilities for provider in resolved_providers.values()]
        filter_errors = collect_filter_errors(
            list(resolved_providers.values()), bundle, query_ids=selected_ids
        )
        comparability = evaluate_comparability(
            config=config,
            bundle=bundle,
            capabilities=provider_caps,
            filter_errors=filter_errors,
            query_ids=selected_ids,
        )
        expected_calls = len(query_ids) * len(resolved_providers)
        limit_blockers = [
            check["detail"]
            for check in comparability["blockers"]
            if check["id"] == "result_limit"
        ]
        filter_blockers = [
            check["detail"]
            for check in comparability["blockers"]
            if check["id"] == "filter_support"
        ]
        return {
            "comparability": comparability,
            "filter_errors": filter_errors,
            "expected_calls": expected_calls,
            "query_count": len(query_ids),
            "provider_count": len(resolved_providers),
            "can_run": not limit_blockers and not filter_blockers,
            "blocking_reasons": limit_blockers + filter_blockers,
            "providers": [
                {
                    "id": provider.config.id,
                    "provider": provider.config.provider,
                    "name": provider.config.name,
                    "execution_mode": provider.config.execution_mode,
                    "capabilities": provider.capabilities.model_dump(mode="json"),
                }
                for provider in resolved_providers.values()
            ],
        }
    finally:
        if providers is None:
            for provider in resolved_providers.values():
                with contextlib.suppress(Exception):
                    provider.close()


def create_run(
    store: RunStore,
    *,
    workspace: Workspace,
    bundle: DatasetBundle,
    config: RunConfig,
    transport: Any | None = None,
    run_id: str | None = None,
    initial_status: str = "pending",
) -> BenchmarkRunRecord:
    """Validate and register a run plus all pending query/provider pairs."""

    preflight = preflight_config(config, workspace=workspace, bundle=bundle, transport=transport)
    if not preflight["can_run"]:
        raise ConfigError(
            "Benchmark configuration cannot run as requested: "
            + " ".join(str(reason) for reason in preflight["blocking_reasons"])
        )
    query_ids = selected_queries(bundle, config)
    pairs = [
        (query_id, provider_config.id)
        for query_id in query_ids
        for provider_config in config.providers
    ]
    identifier = run_id or new_id("run")
    if store.get_run(identifier) is not None:
        raise ConfigError(f"Run id already exists: {identifier}")
    if config.dataset_manifest_sha256 is None:
        config = config.model_copy(update={"dataset_manifest_sha256": dataset_manifest_sha256(bundle)})
    elif config.dataset_manifest_sha256 != dataset_manifest_sha256(bundle):
        raise ConfigError("Run config dataset_manifest_sha256 does not match the frozen dataset manifest.")
    if config.metric_version is None:
        config = config.model_copy(update={"metric_version": METRIC_IMPLEMENTATION_VERSION})
    elif config.metric_version != METRIC_IMPLEMENTATION_VERSION:
        raise ConfigError(
            f"Run config metric_version {config.metric_version!r} is not supported by this build "
            f"({METRIC_IMPLEMENTATION_VERSION!r}); create a new run with current metric semantics."
        )
    return store.create_run(
        identifier,
        config,
        environment_snapshot(config.seed),
        pairs=pairs,
        initial_status=initial_status,
    )


def create_retry_failed_run(
    store: RunStore,
    *,
    workspace: Workspace,
    run_id: str,
    name: str | None = None,
) -> tuple[BenchmarkRunRecord, list[str]]:
    """Create a new immutable run for every query with at least one failed call.

    The new run uses the source run's exact config, providers and dataset snapshot,
    restricted to those query ids. All providers are re-run for each selected
    query, including provider/query pairs that had previously succeeded. The
    source run and its evidence are never modified.
    """

    source = store.require_run(run_id)
    if source.status not in TERMINAL_STATUSES:
        raise RunStateError(f"Run {run_id} is not terminal ({source.status}); wait for it before retrying failed calls.")
    failed_query_ids = sorted(
        {item["query_id"] for item in store.items(run_id) if item["status"] == "failed"}
    )
    if not failed_query_ids:
        raise RunStateError(f"Run {run_id} has no failed provider calls to retry.")
    from .datasets import DatasetStore

    bundle = DatasetStore(workspace).load(source.config.dataset_id, source.config.dataset_version)
    if content_sha256(bundle) != source.config.dataset_sha256:
        raise ConfigError(
            "Dataset snapshot no longer matches the run's recorded content hash; refusing to create a retry from changed evidence."
        )
    retry_name = (name if name is not None else f"Retry failed: {source.config.name}").strip()
    if not retry_name:
        raise ConfigError("Retry run name must not be empty.")
    if len(retry_name) > 180:
        retry_name = retry_name[:180].rstrip()
    lineage = f"Retry failed queries from run {run_id}."
    notes = f"{source.config.notes}\n{lineage}" if source.config.notes else lineage
    updated = source.config.model_dump(mode="python")
    updated.update({"name": retry_name, "query_ids": failed_query_ids, "notes": notes})
    config = RunConfig.model_validate(updated)
    record = create_run(store, workspace=workspace, bundle=bundle, config=config)
    return record, failed_query_ids


MAX_RETRY_AFTER_SECONDS = 300.0


def _retry_delay(exc: BenchmarkError, *, attempt: int, base_seconds: float) -> float:
    if isinstance(exc, ProviderRateLimitError) and exc.retry_after_seconds is not None:
        return min(max(0.0, exc.retry_after_seconds), MAX_RETRY_AFTER_SECONDS)
    return min(base_seconds * (2**attempt), 60.0)


def _retry_after_exceeds_budget(exc: BenchmarkError) -> bool:
    """Whether a server-requested throttle wait is longer than the retry budget allows."""

    return (
        isinstance(exc, ProviderRateLimitError)
        and exc.retry_after_seconds is not None
        and exc.retry_after_seconds > MAX_RETRY_AFTER_SECONDS
    )


def _execute_item(
    *,
    run_id: str,
    store: RunStore,
    config: RunConfig,
    query: Any,
    provider: Provider,
    judgments: list[Any],
    stop_event: threading.Event,
    throttle_events: list[int],
    throttle_lock: threading.Lock,
    claim_attempt: int | None = None,
    cancel_token: CancellationToken | None = None,
    limiter: AdaptiveProviderLimiter | None = None,
) -> str:
    """Run one query/provider item with bounded retries and isolated failure capture."""

    retry_attempt = 0
    retries = 0
    throttled = 0
    response: RetrievalResponse | None = None
    last_error: BenchmarkError | None = None
    started = time.perf_counter()
    while True:
        if cancel_token is not None and cancel_token.cancelled:
            return "cancelled"
        try:
            with cancellation_scope(cancel_token):
                response = provider.query(
                    query,
                    limit=config.k,
                    timeout_seconds=config.timeout_seconds,
                )
        except BenchmarkError as exc:
            if (
                getattr(exc, "code", None) == "REQUEST_CANCELLED"
                or (cancel_token is not None and cancel_token.cancelled)
            ):
                # Leave the item running for atomic finalization to settle as
                # cancelled; a user cancellation is not a provider failure.
                return "cancelled"
            if limiter is not None and isinstance(exc, ProviderRateLimitError):
                limiter.note_throttle(provider.config.id)
            last_error = exc
            if getattr(exc, "retryable", False) and retry_attempt < config.max_retries:
                if stop_event.is_set():
                    released = store.release_item(
                        run_id, query.id, provider.config.id, attempt=claim_attempt
                    )
                    return "pending" if released else "cancelled"
                if _retry_after_exceeds_budget(exc):
                    # Retrying after the cap would violate the server's requested
                    # wait. Fail this item now rather than silently shortening it.
                    last_error = ProviderRateLimitError(
                        f"{exc.message} Requested Retry-After of "
                        f"{exc.retry_after_seconds:.1f}s exceeds the "
                        f"{MAX_RETRY_AFTER_SECONDS:.0f}s retry budget; retry was not attempted.",
                        retry_after_seconds=exc.retry_after_seconds,
                    )
                    break
                retries += 1
                if isinstance(exc, ProviderRateLimitError):
                    throttled += 1
                delay = _retry_delay(exc, attempt=retry_attempt, base_seconds=config.backoff_seconds)
                retry_attempt += 1
                if stop_event.wait(delay):
                    released = store.release_item(
                        run_id, query.id, provider.config.id, attempt=claim_attempt
                    )
                    return "pending" if released else "cancelled"
                continue
            break
        except Exception as exc:  # isolate unexpected adapter defects per query
            latency_ms = (time.perf_counter() - started) * 1000.0
            error = ErrorRecord(
                code="UNEXPECTED_ERROR",
                message=f"{type(exc).__name__}: {str(exc)[:300] or 'unexpected provider failure'}",
                error_class=type(exc).__name__,
                retryable=False,
            )
            evaluation = failed_query_evaluation(
                query_id=query.id,
                provider_id=provider.config.id,
                error=error,
                judgments=judgments,
                k=config.k,
                relevance_threshold=config.relevance_threshold,
            ).model_copy(
                update={
                    "latency_ms": round(latency_ms, 4),
                    "retry_count": retries,
                    "throttled_count": throttled,
                }
            )
            stored = store.fail_item(
                run_id,
                query.id,
                provider.config.id,
                error,
                evaluation,
                latency_ms=round(latency_ms, 4),
                attempt=claim_attempt,
            )
            return "failed" if stored else "cancelled"
        # The provider call has returned. Evaluation and checkpoint persistence
        # are engine responsibilities; their failures propagate to the worker
        # supervisor so the run pauses and the successful response is not
        # discarded as a misclassified provider failure.
        latency_ms = (time.perf_counter() - started) * 1000.0
        if limiter is not None:
            limiter.note_success(provider.config.id)
        response = response.model_copy(
            update={
                "retry_count": retries,
                "throttled_count": throttled,
                "latency_ms": round(latency_ms, 4),
            }
        )
        if throttled:
            with throttle_lock:
                throttle_events[0] += throttled
        evaluation = evaluate_retrieval(
            query_id=query.id,
            provider_id=provider.config.id,
            response=response,
            judgments=judgments,
            k=config.k,
            relevance_threshold=config.relevance_threshold,
        ).model_copy(
            update={
                "latency_ms": round(latency_ms, 4),
                "retry_count": retries,
                "throttled_count": throttled,
            }
        )
        stored = store.complete_item(
            run_id,
            query.id,
            provider.config.id,
            response,
            evaluation,
            latency_ms=round(latency_ms, 4),
            store_raw=config.store_raw_responses,
            attempt=claim_attempt,
        )
        return "completed" if stored else "cancelled"
    if last_error is None:
        from .errors import ProviderError

        last_error = ProviderError(
            "Provider call was interrupted before a response or error was recorded.",
            code="PROVIDER_INTERRUPTED",
            retryable=True,
        )
    latency_ms = (time.perf_counter() - started) * 1000.0
    error = ErrorRecord(
        code=last_error.code,
        message=last_error.message[:500],
        error_class=type(last_error).__name__,
        retryable=bool(getattr(last_error, "retryable", False)),
        http_status=getattr(last_error, "http_status", None),
    )
    evaluation = failed_query_evaluation(
        query_id=query.id,
        provider_id=provider.config.id,
        error=error,
        judgments=judgments,
        k=config.k,
        relevance_threshold=config.relevance_threshold,
    ).model_copy(
        update={
            "latency_ms": round(latency_ms, 4),
            "retry_count": retries,
            "throttled_count": throttled,
        }
    )
    stored = store.fail_item(
        run_id,
        query.id,
        provider.config.id,
        error,
        evaluation,
        latency_ms=round(latency_ms, 4),
        attempt=claim_attempt,
    )
    return "failed" if stored else "cancelled"


def _run_worker(
    *,
    run_id: str,
    store: RunStore,
    config: RunConfig,
    query: Any,
    provider: Provider,
    judgments: list[Any],
    stop_event: threading.Event,
    throttle_events: list[int],
    throttle_lock: threading.Lock,
    claim_attempt: int | None = None,
    cancel_token: CancellationToken | None = None,
    limiter: AdaptiveProviderLimiter | None = None,
) -> str:
    return _execute_item(
        run_id=run_id,
        store=store,
        config=config,
        query=query,
        provider=provider,
        judgments=judgments,
        stop_event=stop_event,
        throttle_events=throttle_events,
        throttle_lock=throttle_lock,
        claim_attempt=claim_attempt,
        cancel_token=cancel_token,
        limiter=limiter,
    )


def execute_run(
    *,
    store: RunStore,
    workspace: Workspace,
    run_id: str,
    transport: Any | None = None,
    on_progress: Callable[[dict[str, Any]], None] | None = None,
    interrupt_pauses: bool = False,
) -> dict[str, Any]:
    """Execute pending work for a run, checkpointing after every item.

    Execution requires a SQLite-backed cross-process lease. A second runner is
    refused while the lease is live; an expired lease can be recovered safely.
    """

    run = store.require_run(run_id)
    if run.status in TERMINAL_STATUSES:
        raise RunStateError(f"Run {run_id} is already terminal ({run.status}).")
    owner_id = new_id("owner")
    lease_ttl = 60.0
    if not store.acquire_run_lease(run_id, owner_id, ttl_seconds=lease_ttl):
        raise RunStateError(
            f"Run {run_id} already has an active execution owner; refusing duplicate execution."
        )
    heartbeat_stop = threading.Event()
    lease_lost = threading.Event()

    def _heartbeat() -> None:
        while not heartbeat_stop.wait(lease_ttl / 3.0):
            try:
                if not store.renew_run_lease(run_id, owner_id, ttl_seconds=lease_ttl):
                    lease_lost.set()
                    return
            except Exception:
                lease_lost.set()
                return

    heartbeat = threading.Thread(
        target=_heartbeat, name=f"rab-lease-{run_id}", daemon=True
    )
    heartbeat.start()
    try:
        run = store.require_run(run_id)
        if run.status in TERMINAL_STATUSES:
            return {
                "run_id": run_id,
                "status": run.status,
                "counts": store.counts(run_id),
                "worker_errors": [],
            }
        if run.status == "cancelling":
            final_status = store.finalize_run(run_id, owner_id=owner_id)
            return {
                "run_id": run_id,
                "status": final_status,
                "counts": store.counts(run_id),
                "worker_errors": [],
            }
        config = run.config
        from .datasets import DatasetStore

        bundle = DatasetStore(workspace).load(config.dataset_id, config.dataset_version)
        if content_sha256(bundle) != config.dataset_sha256:
            raise ConfigError("Dataset content changed after the run was created; refusing to resume.")
        if (
            config.dataset_manifest_sha256 is not None
            and dataset_manifest_sha256(bundle) != config.dataset_manifest_sha256
        ):
            raise ConfigError(
                "Dataset manifest/provenance changed after the run was created; refusing to resume."
            )
        providers = build_providers(config, workspace=workspace, bundle=bundle, transport=transport)
        try:
            queries_by_id = {query.id: query for query in bundle.queries}
            items = store.items(run_id)
            missing_queries = {item["query_id"] for item in items} - set(queries_by_id)
            if missing_queries:
                raise ConfigError(
                    f"Run references queries missing from the dataset: {', '.join(sorted(missing_queries)[:5])}"
                )
            if any(item["provider_id"] not in providers for item in items):
                raise ConfigError("Run references a provider that is no longer built in or could not be constructed.")

            preflight = preflight_config(
                config, workspace=workspace, bundle=bundle, transport=None, providers=providers
            )
            if not preflight["can_run"]:
                raise ConfigError(
                    "Run configuration fails provider request validation: "
                    + " ".join(preflight["blocking_reasons"])
                )

            recovered = store.requeue_running(run_id)
            if recovered:
                store.add_event(run_id, "recovered_running_items", {"count": recovered})
            store.set_run_status(
                run_id,
                "running",
                allowed_from={"pending", "paused", "running"},
                event="execution_started",
            )

            stop_event = threading.Event()
            pause_requested = threading.Event()
            cancel_token = CancellationToken()
            limiter = AdaptiveProviderLimiter(providers, config.concurrency)
            throttle_events = [0]
            throttle_lock = threading.Lock()
            worker_exceptions: list[str] = []
            previous_handler: Any = None

            if interrupt_pauses:
                def _handle_sigint(_signum: int, _frame: Any) -> None:
                    pause_requested.set()
                    stop_event.set()

                try:
                    previous_handler = signal.getsignal(signal.SIGINT)
                    signal.signal(signal.SIGINT, _handle_sigint)
                except (ValueError, OSError):
                    previous_handler = None

            try:
                with ThreadPoolExecutor(max_workers=config.concurrency, thread_name_prefix="rab-query") as pool:
                    active: dict[Future[str], dict[str, Any]] = {}
                    while True:
                        if lease_lost.is_set():
                            worker_exceptions.append(
                                "Run execution lease was lost; stopping before claiming more work."
                            )
                            stop_event.set()
                            break
                        current = store.require_run(run_id)
                        if current.status in {"cancelling", "cancelled"}:
                            cancel_token.cancel()
                        if current.status in {"paused", "cancelling"} or current.status in TERMINAL_STATUSES:
                            stop_event.set()
                            break
                        if pause_requested.is_set():
                            stop_event.set()
                            break
                        free_slots = config.concurrency - len(active)
                        if free_slots > 0:
                            capacity_now: dict[str, int] = {}
                            for provider_id in providers:
                                running_for_provider = sum(
                                    1 for item in active.values() if item["provider_id"] == provider_id
                                )
                                capacity_now[provider_id] = max(
                                    0, limiter.limit_for(provider_id) - running_for_provider
                                )
                            claimed = store.claim_items(
                                run_id, free_slots, provider_capacities=capacity_now
                            )
                            for item in claimed:
                                provider = providers[item["provider_id"]]
                                query = queries_by_id[item["query_id"]]
                                future = pool.submit(
                                    _run_worker,
                                    run_id=run_id,
                                    store=store,
                                    config=config,
                                    query=query,
                                    provider=provider,
                                    judgments=bundle.judgments,
                                    stop_event=stop_event,
                                    throttle_events=throttle_events,
                                    throttle_lock=throttle_lock,
                                    claim_attempt=item.get("attempts"),
                                    cancel_token=cancel_token,
                                    limiter=limiter,
                                )
                                active[future] = item
                        if not active:
                            if store.pending_count(run_id) == 0:
                                break
                            # A state transition may have arrived between claim attempts.
                            time.sleep(0.05)
                            continue
                        done, _ = wait(active.keys(), timeout=0.2, return_when=FIRST_COMPLETED)
                        for future in done:
                            active.pop(future, None)
                            try:
                                future.result()
                            except Exception as exc:  # persistence/worker infrastructure failure
                                worker_exceptions.append(f"{type(exc).__name__}: {str(exc)[:300]}")
                                store.add_event(run_id, "worker_error", {"message": worker_exceptions[-1]})
                                stop_event.set()
                        if on_progress is not None:
                            on_progress(store.progress(run_id))
                        if worker_exceptions:
                            break
                    # Drain already-claimed in-flight work. Pending items are not started.
                    while active:
                        if store.require_run(run_id).status in {"cancelling", "cancelled"}:
                            cancel_token.cancel()
                        drained, _ = wait(list(active), timeout=0.2, return_when=FIRST_COMPLETED)
                        for future in drained:
                            active.pop(future, None)
                            try:
                                future.result()
                            except Exception as exc:
                                worker_exceptions.append(f"{type(exc).__name__}: {str(exc)[:300]}")
                                store.add_event(run_id, "worker_error", {"message": worker_exceptions[-1]})
            finally:
                if interrupt_pauses and previous_handler is not None:
                    with contextlib.suppress(ValueError, OSError):
                        signal.signal(signal.SIGINT, previous_handler)

            final_status = store.finalize_run(
                run_id,
                owner_id=owner_id,
                request_pause=pause_requested.is_set() or bool(worker_exceptions),
                pause_event="paused_after_worker_error" if worker_exceptions else "paused",
                worker_errors=worker_exceptions,
            )
            return {
                "run_id": run_id,
                "status": final_status,
                "counts": store.counts(run_id),
                "worker_errors": worker_exceptions,
            }
        finally:
            for provider in providers.values():
                with contextlib.suppress(Exception):
                    provider.close()

    finally:
        heartbeat_stop.set()
        heartbeat.join(timeout=2.0)
        store.release_run_lease(run_id, owner_id)


def run_benchmark(
    *,
    store: RunStore,
    workspace: Workspace,
    bundle: DatasetBundle,
    config: RunConfig,
    transport: Any | None = None,
    on_progress: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    record = create_run(store, workspace=workspace, bundle=bundle, config=config, transport=transport)
    result = execute_run(
        store=store,
        workspace=workspace,
        run_id=record.id,
        transport=transport,
        on_progress=on_progress,
        interrupt_pauses=True,
    )
    result["created"] = True
    return result


def pause_run(store: RunStore, run_id: str) -> BenchmarkRunRecord:
    run = store.require_run(run_id)
    if run.status == "paused":
        return run
    if run.status != "running":
        raise RunStateError(f"Only a running benchmark can be paused; current status is {run.status}.")
    store.set_run_status(run_id, "paused", allowed_from={"running"}, event="pause_requested")
    return store.require_run(run_id)


def cancel_run(store: RunStore, run_id: str) -> BenchmarkRunRecord:
    run = store.require_run(run_id)
    if run.status in {"cancelled", "completed", "completed_with_errors", "failed"}:
        raise RunStateError(f"Run is already terminal ({run.status}).")
    if run.status == "cancelling":
        return run
    if run.status in {"pending", "paused"}:
        store.set_run_status(run_id, "cancelling", allowed_from={run.status}, event="cancel_requested")
        store.cancel_unfinished_items(run_id)
        store.set_run_status(run_id, "cancelled", allowed_from={"cancelling"}, event="cancelled")
    elif store.lease_owner(run_id) is None:
        # No live owner can observe the cancellation request (for example a
        # process crashed while running). Settle the run atomically.
        store.set_run_status(run_id, "cancelling", allowed_from={"running"}, event="cancel_requested")
        store.cancel_unfinished_items(run_id)
        store.set_run_status(run_id, "cancelled", allowed_from={"cancelling"}, event="cancelled")
    else:  # running under an active lease; its owner will finalize cancellation
        store.set_run_status(run_id, "cancelling", allowed_from={"running"}, event="cancel_requested")
    return store.require_run(run_id)

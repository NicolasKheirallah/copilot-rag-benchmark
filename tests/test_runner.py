"""Checkpointed execution, retries, pause/resume/cancel, and comparison semantics."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

import pytest

from copilot_rag_benchmark.analysis import (
    _costs_for_provider,
    _failure_breakdown_for_provider,
    _throughput_for_provider,
    build_query_detail,
    build_run_detail,
    compare_runs,
    get_run_context,
)
from copilot_rag_benchmark.api import JobManager
from copilot_rag_benchmark.cancellation import current_cancellation
from copilot_rag_benchmark.datasets import DatasetStore, content_sha256
from copilot_rag_benchmark.errors import (
    ConfigError,
    ConflictError,
    ProviderError,
    ProviderInputError,
    ProviderRateLimitError,
    RunStateError,
)
from copilot_rag_benchmark.models import (
    CostObservation,
    DatasetBundle,
    DatasetManifest,
    Document,
    Query,
    RelevanceJudgment,
    RetrievalResponse,
    RunConfig,
)
from copilot_rag_benchmark.providers import default_provider_config
from copilot_rag_benchmark.providers.local_rag import LocalRetrievalProvider
from copilot_rag_benchmark.providers.workiq import (
    WORKIQ_PAYLOAD_KEY,
    WorkIQRetrievalProvider,
)
from copilot_rag_benchmark.runner import (
    _retry_after_exceeds_budget,
    _retry_delay,
    build_providers,
    cancel_run,
    create_retry_failed_run,
    create_run,
    execute_run,
    pause_run,
    preflight_config,
    run_benchmark,
)
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.synthetic import generate_synthetic_dataset
from copilot_rag_benchmark.workspace import Workspace


def test_local_benchmark_completes_with_checkpoints_and_honest_analysis(
    run_local, workspace: Workspace
) -> None:
    result = run_local(keys=("local-bm25", "local-hybrid"), k=5, bootstrap_samples=40)
    assert result["status"] == "completed"
    assert result["counts"] == {"pending": 0, "running": 0, "completed": 54, "failed": 0, "cancelled": 0, "total": 54}
    run_id = result["run_id"]
    with RunStore(workspace) as store:
        record = store.require_run(run_id)
        assert record.status == "completed"
        assert record.started_at is not None and record.finished_at is not None
        items = store.items(run_id)
        assert len(items) == 54
        assert all(item["status"] == "completed" for item in items)
        assert all(item["response"] is not None and item["evaluation"] is not None for item in items)
        assert {item["provider_id"] for item in items} == {"local-bm25", "local-hybrid"}
        run_list = store.list_runs()
        assert run_list[0]["id"] == run_id
        assert run_list[0]["completed_items"] == 54
        assert run_list[0]["failed_items"] == 0
        assert store.progress(run_id)["completed_fraction"] == 1.0
        detail = build_run_detail(
            store, workspace, run_id, include_queries=True, include_query_hits=False, include_raw=False
        )
        assert detail["run"]["name"] == "Test benchmark"
        assert detail["run"]["clock"]["elapsed_seconds"] is not None
        assert detail["totals"]["calls_completed"] == 54
        assert detail["totals"]["calls_failed"] == 0
        assert detail["dataset"]["manifest"]["synthetic"] is True
        assert detail["comparability"]["status"] == "comparable"
        assert detail["comparability"]["rankings_allowed"] is True
        assert len(detail["providers"]) == 2
        providers = {p["provider_id"]: p for p in detail["providers"]}
        assert providers.keys() == {"local-bm25", "local-hybrid"}
        for provider in providers.values():
            assert provider["queries_completed"] == 27
            assert provider["queries_failed"] == 0
            assert provider["error_rate"] == 0.0
            assert provider["metrics"]["ndcg@5"]["n"] == 27
            assert "ndcg@5" in provider["metrics"] and "coverage@5" in provider["metrics"]
            assert provider["latency"]["n"] == 27
            assert provider["cost"]["api_calls_observed"] == 0
            assert provider["cost"]["not_billed_usd"] == 0.0
            assert provider["throughput"]["terminal_calls_in_window"] == 27
            assert provider["throughput"]["completed_calls_in_window"] == 27
            assert provider["throughput"]["window_seconds"] is not None
            assert provider["throughput"]["completed_calls_per_second"] is not None
            assert provider["cost"]["unknown_cost_queries"] == 0
            assert provider["execution_mode"] == "local"
            # A directly constructed RunConfig may leave corpus_binding unset;
            # the local reference provider is still bound to the frozen bundle
            # by construction (Builder/API paths may declare the digest too).
            assert provider["config_public"]["corpus_binding"] in {None, record.config.dataset_sha256}
            assert provider["config_public"]["indexing_status"] == "complete"
        assert len(detail["query_results"]) == 27
        row = detail["query_results"][0]
        assert set(row) >= {"query_id", "text", "category", "language", "difficulty", "providers", "filters"}
        assert set(row["providers"]) == {"local-bm25", "local-hybrid"}
        assert row["providers"]["local-bm25"]["status"] == "completed"
        assert "ndcg@5" in row["providers"]["local-bm25"]["metrics"]
        assert any("SYNTHETIC DATASET" in limitation for limitation in detail["limitations"])
        assert any("grounded-answer" in limitation for limitation in detail["limitations"])
        assert detail["metric_definitions"]["ndcg"].startswith("Exponential-gain")
        events = store.events(run_id)
        assert [event["kind"] for event in events][:2] == ["created", "execution_started"]
        assert any(event["kind"] == "finished" for event in events)
        # Query detail contains the preserved response/evidence, and the raw
        # payload is null for an in-process local provider.
        record, bundle = get_run_context(store, workspace, run_id)
        query_detail = build_query_detail(record, bundle, store.items(run_id), row["query_id"], include_raw=True)
        assert query_detail["query"]["id"] == row["query_id"]
        assert query_detail["judgments"]
        assert len(query_detail["providers"]) == 2
        first_provider = query_detail["providers"][0]
        assert first_provider["status"] == "completed"
        assert first_provider["hits"][0]["document_exists_in_corpus"] is True
        assert first_provider["response"]["raw_response"] is None
        assert first_provider["response"]["cost"]["basis"] == "not_billed"
        assert "judged_grade" in first_provider["hits"][0]


def test_query_selection_preserves_dataset_order_and_rejects_unknown(
    run_local, bundle, config_factory
) -> None:
    wanted_ids = [bundle.queries[2].id, bundle.queries[0].id]
    result = run_local(config=config_factory(query_ids=wanted_ids, k=5, bootstrap_samples=10))
    assert result["counts"]["total"] == 2
    assert result["status"] == "completed"
    with pytest.raises(ConfigError, match="unknown query ids"):
        config = config_factory(query_ids=["not-a-query"], k=5)
        from copilot_rag_benchmark.runner import preflight_config

        preflight_config(config, workspace=Workspace("/tmp/nonexistent"), bundle=bundle)
    # selected_queries is pure and directly demonstrates order preservation.
    from copilot_rag_benchmark.runner import selected_queries

    config = config_factory(query_ids=wanted_ids, k=5)
    assert selected_queries(bundle, config) == [bundle.queries[0].id, bundle.queries[2].id]
    with pytest.raises(ConfigError, match="selects no queries"):
        selected_queries(bundle, config_factory(query_ids=[], k=5))


def test_pause_then_resume_does_not_repeat_or_lose_completed_work(
    workspace: Workspace, bundle, config_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    query_ids = [query.id for query in bundle.queries[:4]]
    config = config_factory(keys=("local-bm25",), query_ids=query_ids, k=5, concurrency=1, max_retries=0, bootstrap_samples=10)
    original = LocalRetrievalProvider.execute
    executed: list[str] = []
    started_second = threading.Event()
    release = threading.Event()
    state = {"block": True}

    def slow_execute(self, query: Query, *, limit: int, timeout_seconds: float):
        executed.append(query.id)
        if state["block"] and len(executed) >= 2:
            started_second.set()
            assert release.wait(10), "test did not release the blocked in-flight call"
        return original(self, query, limit=limit, timeout_seconds=timeout_seconds)

    monkeypatch.setattr(LocalRetrievalProvider, "execute", slow_execute)
    with RunStore(workspace) as store:
        record = create_run(store, workspace=workspace, bundle=bundle, config=config)
        results: list[dict[str, Any]] = []
        errors: list[BaseException] = []

        def runner() -> None:
            try:
                results.append(execute_run(store=store, workspace=workspace, run_id=record.id))
            except BaseException as exc:  # pragma: no cover - only on broken orchestration
                errors.append(exc)

        thread = threading.Thread(target=runner, name="pause-resume-test")
        thread.start()
        assert started_second.wait(10), "runner never reached the second query"
        assert store.require_run(record.id).status == "running"
        pause_run(store, record.id)
        release.set()
        thread.join(timeout=20)
        assert not thread.is_alive()
        assert not errors, errors
        assert results and results[0]["status"] == "paused"
        assert store.require_run(record.id).status == "paused"
        counts = store.counts(record.id)
        assert counts["completed"] == 2
        assert counts["pending"] == 2
        assert counts["running"] == 0
        # Pause itself is idempotent once paused and cannot resume implicitly.
        assert pause_run(store, record.id).status == "paused"
        assert executed == query_ids[:2]

        # Let the wrapper stop blocking, then resume. Only the two pending
        # queries may run; the wrapper keeps recording them.
        state["block"] = False
        resumed = execute_run(store=store, workspace=workspace, run_id=record.id)
        assert resumed["status"] == "completed"
        assert store.counts(record.id)["completed"] == 4
        assert executed == query_ids  # each query exactly once, no repeated completed work
        with pytest.raises(RunStateError, match="already terminal"):
            execute_run(store=store, workspace=workspace, run_id=record.id)
        with pytest.raises(RunStateError, match="already terminal"):
            cancel_run(store, record.id)


def test_cancel_cooperatively_aborts_in_flight_provider_without_failure(
    workspace: Workspace, bundle, config_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = config_factory(
        keys=("local-bm25",),
        query_ids=[bundle.queries[0].id, bundle.queries[1].id],
        k=5,
        concurrency=1,
        max_retries=0,
        bootstrap_samples=10,
    )
    entered = threading.Event()
    observed: list[bool] = []

    def cooperative(self, query, *, limit, timeout_seconds):
        token = current_cancellation()
        assert token is not None
        entered.set()
        if token.wait(10):
            observed.append(token.cancelled)
            raise ProviderError("request cancelled", code="REQUEST_CANCELLED", retryable=False)
        raise AssertionError("test did not cancel the blocking provider call")

    monkeypatch.setattr(LocalRetrievalProvider, "execute", cooperative)
    with RunStore(workspace) as store:
        record = create_run(store, workspace=workspace, bundle=bundle, config=config)
        results: list[dict[str, Any]] = []
        errors: list[BaseException] = []

        def runner() -> None:
            try:
                results.append(execute_run(store=store, workspace=workspace, run_id=record.id))
            except BaseException as exc:  # pragma: no cover - only broken orchestration
                errors.append(exc)

        thread = threading.Thread(target=runner, name="cancel-cooperative-test")
        thread.start()
        assert entered.wait(10), "provider call never started"
        started_cancel = time.monotonic()
        cancelled = cancel_run(store, record.id)
        assert cancelled.status == "cancelling"
        thread.join(timeout=5)
        assert not thread.is_alive(), "cancel did not interrupt the blocking provider"
        assert time.monotonic() - started_cancel < 2.0
        assert not errors, errors
        assert results and results[0]["status"] == "cancelled"
        assert results[0]["worker_errors"] == []
        counts = store.counts(record.id)
        assert counts == {
            "pending": 0,
            "running": 0,
            "completed": 0,
            "failed": 0,
            "cancelled": 2,
            "total": 2,
        }
        assert observed == [True]
        assert store.lease_owner(record.id) is None


def test_pause_and_cancel_state_rules_and_pending_cancellation(
    workspace: Workspace, bundle, config_factory
) -> None:
    config = config_factory(keys=("local-bm25",), query_ids=[bundle.queries[0].id, bundle.queries[1].id], k=5)
    with RunStore(workspace) as store:
        record = create_run(store, workspace=workspace, bundle=bundle, config=config)
        assert record.status == "pending"
        with pytest.raises(RunStateError, match="Only a running benchmark can be paused"):
            pause_run(store, record.id)
        cancelled = cancel_run(store, record.id)
        assert cancelled.status == "cancelled"
        assert store.counts(record.id)["pending"] == 0
        assert store.counts(record.id)["cancelled"] == 2
        # Cancellation retries are idempotent and must not append another event.
        assert cancel_run(store, record.id).status == "cancelled"
        cancelled_events = [e for e in store.events(record.id) if e["kind"] == "cancelled"]
        assert len(cancelled_events) == 1
        with pytest.raises(RunStateError, match="already terminal"):
            execute_run(store=store, workspace=workspace, run_id=record.id)


def test_retry_after_and_backoff_are_bounded() -> None:
    throttled = ProviderRateLimitError("slow", retry_after_seconds=5.0)
    assert _retry_delay(throttled, attempt=0, base_seconds=0.1) == 5.0
    throttled_huge = ProviderRateLimitError("slow", retry_after_seconds=1000.0)
    assert _retry_delay(throttled_huge, attempt=0, base_seconds=0.1) == 300.0
    # The delay value is a cap for scheduling only; the worker must not treat an
    # over-budget server-requested wait as permission to retry early.
    assert _retry_after_exceeds_budget(throttled_huge) is True
    assert _retry_after_exceeds_budget(ProviderRateLimitError("slow", retry_after_seconds=300.0)) is False
    transient = ProviderError("boom", retryable=True)
    assert _retry_delay(transient, attempt=0, base_seconds=0.1) == 0.1
    assert _retry_delay(transient, attempt=2, base_seconds=0.1) == 0.4
    assert _retry_delay(transient, attempt=20, base_seconds=0.1) == 60.0


def test_retryable_throttle_is_retried_with_attempt_accounting(
    workspace: Workspace, bundle, config_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = config_factory(
        keys=("local-bm25",),
        query_ids=[bundle.queries[0].id],
        k=5,
        max_retries=2,
        backoff_seconds=0.0,
        bootstrap_samples=10,
    )
    original = LocalRetrievalProvider.execute
    calls: list[str] = []

    def throttled_execute(self, query: Query, *, limit: int, timeout_seconds: float):
        calls.append(query.id)
        if len(calls) <= 2:
            raise ProviderRateLimitError("throttled for test", retry_after_seconds=0.0)
        return original(self, query, limit=limit, timeout_seconds=timeout_seconds)

    monkeypatch.setattr(LocalRetrievalProvider, "execute", throttled_execute)
    with RunStore(workspace) as store:
        result = run_benchmark(store=store, workspace=workspace, bundle=bundle, config=config)
        assert result["status"] == "completed"
        assert result["counts"]["completed"] == 1
        assert len(calls) == 3
        items = store.items(result["run_id"])
        assert items[0]["response"].retry_count == 2
        assert items[0]["response"].throttled_count == 2
        detail = build_run_detail(store, workspace, result["run_id"], include_queries=False)
        summary = detail["providers"][0]
        assert summary["queries_completed"] == 1
        assert summary["queries_failed"] == 0
        assert summary["cost"]["retry_count"] == 2
        assert summary["cost"]["throttled_count"] == 2


def test_nonretryable_and_transient_failures_are_isolated(
    workspace: Workspace, bundle, config_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    query_a, query_b, query_c = bundle.queries[0].id, bundle.queries[1].id, bundle.queries[2].id
    config = config_factory(
        keys=("local-bm25",),
        query_ids=[query_a, query_b, query_c],
        k=5,
        max_retries=2,
        backoff_seconds=0.0,
        bootstrap_samples=10,
    )
    original = LocalRetrievalProvider.execute
    calls: list[str] = []

    def failing_execute(self, query: Query, *, limit: int, timeout_seconds: float):
        calls.append(query.id)
        if query.id == query_a:
            raise ProviderRateLimitError("always throttled", retry_after_seconds=0.0)
        if query.id == query_b:
            raise ProviderInputError("bad request", code="PROVIDER_REQUEST_REJECTED")
        if query.id == query_c:
            raise RuntimeError("adapter defect with internal detail")
        return original(self, query, limit=limit, timeout_seconds=timeout_seconds)

    monkeypatch.setattr(LocalRetrievalProvider, "execute", failing_execute)
    with RunStore(workspace) as store:
        result = run_benchmark(store=store, workspace=workspace, bundle=bundle, config=config)
        assert result["status"] == "failed"  # all three queries failed
        counts = result["counts"]
        assert counts["completed"] == 0 and counts["failed"] == 3
        assert calls.count(query_a) == 3  # initial + two retries
        assert calls.count(query_b) == 1  # non-retryable
        assert calls.count(query_c) == 1  # unexpected exception not retried
        item_by_query = {item["query_id"]: item for item in store.items(result["run_id"])}
        assert item_by_query[query_a]["error"].code == "PROVIDER_RATE_LIMITED"
        assert item_by_query[query_a]["error"].retryable is True
        assert item_by_query[query_b]["error"].code == "PROVIDER_REQUEST_REJECTED"
        assert item_by_query[query_c]["error"].code == "UNEXPECTED_ERROR"
        assert item_by_query[query_c]["error"].error_class == "RuntimeError"
        assert "internal detail" in item_by_query[query_c]["error"].message  # safe adapter defect note
        detail = build_run_detail(store, workspace, result["run_id"], include_queries=True, include_query_hits=False)
        assert detail["providers"][0]["queries_failed"] == 3
        assert detail["providers"][0]["error_rate"] == 1.0
        assert detail["providers"][0]["queries_completed"] == 0
        breakdown = detail["providers"][0]["failure_breakdown"]
        assert breakdown["failed_calls"] == 3
        assert breakdown["categories"] == [
            {"code": "PROVIDER_RATE_LIMITED", "error_class": "ProviderRateLimitError", "retryable": True, "count": 1},
            {"code": "PROVIDER_REQUEST_REJECTED", "error_class": "ProviderInputError", "retryable": False, "count": 1},
            {"code": "UNEXPECTED_ERROR", "error_class": "RuntimeError", "retryable": False, "count": 1},
        ]
        assert detail["providers"][0]["metrics"]["ndcg@5"]["value"] is None
        assert all(metric["value"] is None for metric in detail["providers"][0]["metrics"].values())
        assert detail["run"]["status"] == "failed"
        assert any("No grounded-answer" in note for note in detail["limitations"])
        record, bundle_for_detail = get_run_context(store, workspace, result["run_id"])
        failed_detail = build_query_detail(record, bundle_for_detail, store.items(result["run_id"]), query_a, include_raw=True)
        provider = failed_detail["providers"][0]
        assert provider["status"] == "failed"
        # `attempts` is the number of claim cycles for this query/provider item;
        # per-call retry counts are recorded on the response (when present).
        assert provider["attempts"] == 1
        assert provider["response"] is None
        assert provider["hits"] == []
        assert provider["error"]["code"] == "PROVIDER_RATE_LIMITED"
        assert provider["metrics"] == {}


def test_comparison_pairs_queries_rejects_other_snapshots_and_handles_different_k(
    workspace: Workspace, bundle, config_factory, run_local
) -> None:
    first = run_local(keys=("local-bm25", "local-hybrid"), k=5, bootstrap_samples=50, name="First")
    with RunStore(workspace) as store:
        comparison = compare_runs(
            store,
            workspace,
            left_run_id=first["run_id"],
            left_provider_id="local-bm25",
            right_run_id=first["run_id"],
            right_provider_id="local-hybrid",
        )
        assert comparison["status"] == "comparable"
        assert comparison["rankings_allowed"] is True
        assert comparison["same_k"] is True
        assert comparison["samples"] == 50
        assert len(comparison["checks"]) == 11
        assert {check["id"]: check for check in comparison["checks"]}["cross_run_index_snapshot"]["passed"] is True
        assert all(check["passed"] for check in comparison["checks"])
        assert all(check["severity"] == "pass" for check in comparison["checks"])
        assert comparison["dataset"]["synthetic"] is True
        assert "ndcg@5" in comparison["metrics"]
        ndcg = comparison["metrics"]["ndcg@5"]
        assert ndcg["n"] == 27
        assert ndcg["difference"] == pytest.approx(ndcg["right_mean"] - ndcg["left_mean"])
        assert ndcg["direction"] == "right_minus_left"
        assert ndcg["definition"].startswith("Exponential-gain")
        assert ndcg["ci_low"] <= ndcg["difference"] <= ndcg["ci_high"]
        assert ndcg["failure_penalized"] is True
        assert ndcg["p_value"] is not None and 0.0 <= ndcg["p_value"] <= 1.0
        assert ndcg["p_value_holm"] is not None and ndcg["p_value"] <= ndcg["p_value_holm"] <= 1.0
        assert "coverage@5" not in comparison["metrics"]
        assert comparison["seed_used"] == min(
            comparison["left_seed"], comparison["right_seed"]
        )
        assert comparison["samples"] == min(
            comparison["left_bootstrap_samples"], comparison["right_bootstrap_samples"]
        )
        assert set(comparison["query_meta"]) == {query.id for query in bundle.queries}
        assert all("text" in meta for meta in comparison["query_meta"].values())
        qid = bundle.queries[0].id
        assert comparison["query_metrics"]["left"][qid]["local-bm25"]["status"] == "completed"
        assert "ndcg@5" in comparison["query_metrics"]["left"][qid]["local-bm25"]["metrics"]

        # Same provider, two independent runs, same seeded config: all paired deltas are zero.
        second = run_local(keys=("local-bm25",), k=5, bootstrap_samples=50, name="Second")
        self_compare = compare_runs(
            store,
            workspace,
            left_run_id=first["run_id"],
            left_provider_id="local-bm25",
            right_run_id=second["run_id"],
            right_provider_id="local-bm25",
        )
        assert self_compare["metrics"]["ndcg@5"]["difference"] == pytest.approx(0.0)
        assert self_compare["metrics"]["ndcg@5"]["n"] == 27

        with pytest.raises(ConfigError, match="does not belong|not part of run"):
            compare_runs(
                store,
                workspace,
                left_run_id=first["run_id"],
                left_provider_id="nope",
                right_run_id=second["run_id"],
                right_provider_id="local-bm25",
            )

        # Different K is refused as a comparable ranking; the raw checks still explain why.
        k4 = run_local(keys=("local-bm25",), k=4, bootstrap_samples=20, name="K=4 run")
        different_k = compare_runs(
            store,
            workspace,
            left_run_id=first["run_id"],
            left_provider_id="local-bm25",
            right_run_id=k4["run_id"],
            right_provider_id="local-bm25",
        )
        assert different_k["same_k"] is False
        assert different_k["status"] == "not_comparable"
        assert different_k["rankings_allowed"] is False
        assert different_k["metrics"] == {}
        by_id = {check["id"]: check for check in different_k["checks"]}
        assert by_id["same_top_k"]["passed"] is False
        assert "Left k=5" in by_id["same_top_k"]["detail"]

    # A different dataset snapshot (different seed changes content digest) is rejected.
    other_bundle = generate_synthetic_dataset(seed=99, version="1.0.1")
    DatasetStore(workspace).save(other_bundle)
    other_sha = content_sha256(other_bundle)
    other_config = config_factory(keys=("local-bm25",), k=5, bootstrap_samples=20).model_copy(
        update={
            "name": "Other snapshot",
            "dataset_version": other_bundle.manifest.version,
            "dataset_sha256": other_sha,
        }
    )
    with RunStore(workspace) as store:
        other = run_benchmark(store=store, workspace=workspace, bundle=other_bundle, config=other_config)
        with pytest.raises(ConfigError, match="different dataset snapshots"):
            compare_runs(
                store,
                workspace,
                left_run_id=first["run_id"],
                left_provider_id="local-bm25",
                right_run_id=other["run_id"],
                right_provider_id="local-bm25",
            )


def test_store_reopen_preserves_completed_run(workspace: Workspace, run_local) -> None:
    result = run_local(keys=("local-bm25",), k=5, bootstrap_samples=10)
    with RunStore(workspace) as store:
        first = store.items(result["run_id"])
        assert store.require_run(result["run_id"]).status == "completed"
    with RunStore(workspace) as reopened:
        second = reopened.items(result["run_id"])
        assert [item["status"] for item in second] == [item["status"] for item in first]
        assert [item["evaluation"] for item in second] == [item["evaluation"] for item in first]
        reopened_config = reopened.require_run(result["run_id"]).config
        assert reopened_config.k == 5
        assert reopened_config.dataset_sha256 == content_sha256(DatasetStore(workspace).load("synthetic-enterprise", "1.0.0"))


def _runner_bundle() -> DatasetBundle:
    return DatasetBundle(
        manifest=DatasetManifest(id="tiny-runner", version="1.0.0", name="Tiny runner"),
        documents=[
            Document(id="d0", title="Travel", text="travel expense policy", uri="https://x.test/d0"),
            Document(id="d1", title="Reimbursement", text="reimbursement policy", uri="https://x.test/d1"),
        ],
        queries=[
            Query(id="q0", text="travel expense"),
            Query(id="q1", text="reimbursement policy"),
        ],
        judgments=[
            RelevanceJudgment(query_id="q0", document_id="d0", grade=1),
            RelevanceJudgment(query_id="q1", document_id="d1", grade=1),
        ],
    )


def _save_runner_bundle(tmp_path: Path, bundle: DatasetBundle) -> Workspace:
    workspace = Workspace(tmp_path / "runner-workspace")
    workspace.initialize()
    DatasetStore(workspace).save(bundle)
    return workspace


def _runner_config(
    bundle: DatasetBundle,
    providers: list[Any] | None = None,
    **overrides: Any,
) -> RunConfig:
    values: dict[str, Any] = {
        "name": "Runner regression",
        "dataset_id": bundle.manifest.id,
        "dataset_version": bundle.manifest.version,
        "dataset_sha256": content_sha256(bundle),
        "providers": providers or [default_provider_config("local-bm25")],
        "k": 2,
        "concurrency": 1,
        "max_retries": 0,
        "backoff_seconds": 0.0,
        "timeout_seconds": 2.0,
        "bootstrap_samples": 10,
        "seed": 20260717,
        "store_raw_responses": True,
    }
    values.update(overrides)
    return RunConfig(**values)


def test_cross_run_comparison_withholds_mismatched_units_and_freshness(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = _runner_bundle()
    workspace = _save_runner_bundle(tmp_path, bundle)
    sha = content_sha256(bundle)
    raw = {
        "structuredContent": {
            WORKIQ_PAYLOAD_KEY: {
                "stoppedReason": "completed",
                "results": [
                    {"webUrl": "https://x.test/d0", "markdown": "travel passage"},
                    {"webUrl": "https://x.test/d1", "markdown": "reimbursement passage"},
                ],
            }
        }
    }
    monkeypatch.setattr(
        WorkIQRetrievalProvider,
        "_call_live",
        lambda self, arguments, *, timeout_seconds: raw,
    )

    def workiq_config(freshness: str, name: str) -> RunConfig:
        provider = default_provider_config("workiq-retrieval").model_copy(
            update={
                "execution_mode": "live",
                "indexing_status": "complete",
                "corpus_binding": sha,
                "index_freshness": freshness,
            }
        )
        return _runner_config(bundle, [provider], name=name)

    with RunStore(workspace) as store:
        document_run = run_benchmark(
            store=store,
            workspace=workspace,
            bundle=bundle,
            config=_runner_config(bundle, name="Document run"),
        )
        snapshot_a = run_benchmark(
            store=store,
            workspace=workspace,
            bundle=bundle,
            config=workiq_config("snapshot-A", "Work IQ A"),
        )
        snapshot_b = run_benchmark(
            store=store,
            workspace=workspace,
            bundle=bundle,
            config=workiq_config("snapshot-B", "Work IQ B"),
        )
        baseline = compare_runs(
            store,
            workspace,
            left_run_id=snapshot_a["run_id"],
            left_provider_id="workiq-retrieval",
            right_run_id=snapshot_a["run_id"],
            right_provider_id="workiq-retrieval",
        )
        assert baseline["status"] == "not_comparable"
        assert baseline["rankings_allowed"] is False
        baseline_checks = {check["id"]: check for check in baseline["checks"]}
        assert baseline_checks["ranking_semantics"]["passed"] is False

        unit_mismatch = compare_runs(
            store,
            workspace,
            left_run_id=document_run["run_id"],
            left_provider_id="local-bm25",
            right_run_id=snapshot_a["run_id"],
            right_provider_id="workiq-retrieval",
        )
        unit_checks = {check["id"]: check for check in unit_mismatch["checks"]}
        assert unit_mismatch["status"] == "not_comparable"
        assert unit_mismatch["rankings_allowed"] is False
        assert unit_checks["cross_run_result_unit"]["passed"] is False
        assert unit_checks["cross_run_freshness"]["passed"] is True

        freshness_mismatch = compare_runs(
            store,
            workspace,
            left_run_id=snapshot_a["run_id"],
            left_provider_id="workiq-retrieval",
            right_run_id=snapshot_b["run_id"],
            right_provider_id="workiq-retrieval",
        )
        freshness_checks = {check["id"]: check for check in freshness_mismatch["checks"]}
        assert freshness_mismatch["status"] == "not_comparable"
        assert freshness_mismatch["rankings_allowed"] is False
        assert freshness_checks["cross_run_result_unit"]["passed"] is True
        assert freshness_checks["cross_run_freshness"]["passed"] is False

        def workiq_snapshot_config(snapshot_id: str, sha: str, name: str) -> RunConfig:
            provider = default_provider_config("workiq-retrieval").model_copy(
                update={
                    "execution_mode": "live",
                    "indexing_status": "complete",
                    "corpus_binding": sha_bundle,
                    "index_freshness": "snapshot-C",
                    "index_snapshot_id": snapshot_id,
                    "index_snapshot_sha256": sha,
                }
            )
            return _runner_config(bundle, [provider], name=name)

        sha_bundle = content_sha256(bundle)
        snapshot_c = run_benchmark(
            store=store,
            workspace=workspace,
            bundle=bundle,
            config=workiq_snapshot_config("snap-C", "a" * 64, "Work IQ C"),
        )
        snapshot_d = run_benchmark(
            store=store,
            workspace=workspace,
            bundle=bundle,
            config=workiq_snapshot_config("snap-D", "b" * 64, "Work IQ D"),
        )
        same_snapshot = compare_runs(
            store,
            workspace,
            left_run_id=snapshot_c["run_id"],
            left_provider_id="workiq-retrieval",
            right_run_id=snapshot_c["run_id"],
            right_provider_id="workiq-retrieval",
        )
        same_snapshot_checks = {check["id"]: check for check in same_snapshot["checks"]}
        assert same_snapshot_checks["cross_run_index_snapshot"]["passed"] is True
        snapshot_mismatch = compare_runs(
            store,
            workspace,
            left_run_id=snapshot_c["run_id"],
            left_provider_id="workiq-retrieval",
            right_run_id=snapshot_d["run_id"],
            right_provider_id="workiq-retrieval",
        )
        snapshot_checks = {check["id"]: check for check in snapshot_mismatch["checks"]}
        assert snapshot_mismatch["status"] == "not_comparable"
        assert snapshot_mismatch["rankings_allowed"] is False
        assert snapshot_checks["cross_run_freshness"]["passed"] is True
        assert snapshot_checks["cross_run_index_snapshot"]["passed"] is False


def test_pause_then_cancel_during_active_call_keeps_cancelled_items(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = _runner_bundle()
    workspace = _save_runner_bundle(tmp_path, bundle)
    started = threading.Event()
    release = threading.Event()
    original = LocalRetrievalProvider.execute

    def slow_execute(self, query, *, limit, timeout_seconds):
        if query.id == "q0":
            started.set()
            assert release.wait(10), "test did not release the blocked call"
        return original(self, query, limit=limit, timeout_seconds=timeout_seconds)

    monkeypatch.setattr(LocalRetrievalProvider, "execute", slow_execute)
    with RunStore(workspace) as store:
        record = create_run(
            store,
            workspace=workspace,
            bundle=bundle,
            config=_runner_config(bundle),
        )
        outcome: dict[str, Any] = {}
        errors: list[BaseException] = []

        def run() -> None:
            try:
                outcome["result"] = execute_run(store=store, workspace=workspace, run_id=record.id)
            except BaseException as exc:  # pragma: no cover - assertion below catches leaks
                errors.append(exc)

        thread = threading.Thread(target=run)
        thread.start()
        assert started.wait(10)
        assert pause_run(store, record.id).status == "paused"
        # A live execution owner remains responsible for finalizing; the
        # controller records the request and does not cancel its items itself.
        assert cancel_run(store, record.id).status == "cancelling"
        release.set()
        thread.join(timeout=10)
        assert not thread.is_alive()
        assert not errors
        assert outcome["result"]["status"] == "cancelled"
        assert store.require_run(record.id).status == "cancelled"
        counts = store.counts(record.id)
        # The already-running call was allowed to finish under its live owner;
        # all still-unfinished work was cancelled atomically. No item is left
        # pending/running and cancellation yields one terminal state.
        assert counts["completed"] == 1 and counts["failed"] == 0 and counts["cancelled"] == 1
        assert counts["pending"] == 0 and counts["running"] == 0
        items = store.items(record.id)
        for item in items:
            if item["status"] == "cancelled":
                assert item["response"] is None and item["evaluation"] is None
            else:
                assert item["status"] == "completed" and item["response"] is not None


def test_pause_during_retry_backoff_requeues_query_for_resume(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = _runner_bundle()
    workspace = _save_runner_bundle(tmp_path, bundle)
    calls: list[str] = []
    first_failure = threading.Event()
    failing = [True]
    original = LocalRetrievalProvider.execute

    def flaky_execute(self, query, *, limit, timeout_seconds):
        calls.append(query.id)
        if query.id == "q0" and failing[0]:
            first_failure.set()
            raise ProviderRateLimitError("slow down", retry_after_seconds=None)
        return original(self, query, limit=limit, timeout_seconds=timeout_seconds)

    monkeypatch.setattr(LocalRetrievalProvider, "execute", flaky_execute)
    config = _runner_config(bundle, max_retries=2, backoff_seconds=3.0)
    with RunStore(workspace) as store:
        record = create_run(store, workspace=workspace, bundle=bundle, config=config)
        outcome: dict[str, Any] = {}
        errors: list[BaseException] = []

        def run() -> None:
            try:
                outcome["result"] = execute_run(store=store, workspace=workspace, run_id=record.id)
            except BaseException as exc:  # pragma: no cover
                errors.append(exc)

        thread = threading.Thread(target=run)
        thread.start()
        assert first_failure.wait(10)
        time.sleep(0.15)
        assert pause_run(store, record.id).status == "paused"
        thread.join(timeout=10)
        assert not thread.is_alive()
        assert not errors
        assert outcome["result"]["status"] == "paused"
        paused_counts = store.counts(record.id)
        assert paused_counts["pending"] == 2
        assert paused_counts["failed"] == 0
        assert all(item["status"] == "pending" for item in store.items(record.id))

        failing[0] = False
        resumed = execute_run(store=store, workspace=workspace, run_id=record.id)
        assert resumed["status"] == "completed"
        assert resumed["counts"]["completed"] == 2
        assert calls.count("q0") == 2


def test_long_retry_after_fails_without_retrying_early(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = _runner_bundle()
    workspace = _save_runner_bundle(tmp_path, bundle)
    calls: list[str] = []
    original = LocalRetrievalProvider.execute

    def throttle_one(self, query, *, limit, timeout_seconds):
        calls.append(query.id)
        if query.id == "q0":
            raise ProviderRateLimitError("server requested a long wait", retry_after_seconds=1000.0)
        return original(self, query, limit=limit, timeout_seconds=timeout_seconds)

    monkeypatch.setattr(LocalRetrievalProvider, "execute", throttle_one)
    config = _runner_config(bundle, max_retries=2, backoff_seconds=0.0)
    with RunStore(workspace) as store:
        result = run_benchmark(store=store, workspace=workspace, bundle=bundle, config=config)
        assert result["status"] == "completed_with_errors"
        assert calls.count("q0") == 1
        detail = build_run_detail(store, workspace, result["run_id"], include_queries=False)
        assert detail["providers"][0]["cost"]["retry_count"] == 0
        failed = next(item for item in store.items(result["run_id"]) if item["status"] == "failed")
        assert failed["evaluation"].retry_count == 0
        assert failed["evaluation"].throttled_count == 0
        assert failed["error"].code == "PROVIDER_RATE_LIMITED"
        assert "exceeds the 300s retry budget; retry was not attempted" in failed["error"].message


def test_failed_calls_keep_retry_counts_and_list_progress_is_complete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = _runner_bundle()
    workspace = _save_runner_bundle(tmp_path, bundle)
    calls: list[str] = []
    original = LocalRetrievalProvider.execute

    def always_throttled(self, query, *, limit, timeout_seconds):
        calls.append(query.id)
        if query.id == "q0":
            raise ProviderRateLimitError("always throttled", retry_after_seconds=0.0)
        return original(self, query, limit=limit, timeout_seconds=timeout_seconds)

    monkeypatch.setattr(LocalRetrievalProvider, "execute", always_throttled)
    config = _runner_config(bundle, max_retries=2, backoff_seconds=0.0)
    with RunStore(workspace) as store:
        result = run_benchmark(store=store, workspace=workspace, bundle=bundle, config=config)
        assert result["status"] == "completed_with_errors"
        assert calls.count("q0") == 3
        detail = build_run_detail(store, workspace, result["run_id"], include_queries=False)
        cost = detail["providers"][0]["cost"]
        assert cost["retry_count"] == 2
        assert cost["throttled_count"] == 2
        failed = next(item for item in store.items(result["run_id"]) if item["status"] == "failed")
        assert failed["evaluation"].retry_count == 2
        assert failed["evaluation"].throttled_count == 2
        listed = next(row for row in store.list_runs() if row["id"] == result["run_id"])
        assert listed["progress"] == 1.0
        assert store.progress(result["run_id"])["completed_fraction"] == 1.0


def test_comparison_requires_at_least_two_shared_completed_queries(
    workspace: Workspace, bundle: DatasetBundle, run_local
) -> None:
    ids = [query.id for query in bundle.queries[:3]]
    left_one = run_local(keys=("local-bm25",), query_ids=[ids[0]], k=5, bootstrap_samples=10, name="Left one")
    right_one = run_local(keys=("local-bm25",), query_ids=[ids[1]], k=5, bootstrap_samples=10, name="Right one")
    with RunStore(workspace) as store:
        disjoint = compare_runs(
            store,
            workspace,
            left_run_id=left_one["run_id"],
            left_provider_id="local-bm25",
            right_run_id=right_one["run_id"],
            right_provider_id="local-bm25",
        )
        disjoint_checks = {check["id"]: check for check in disjoint["checks"]}
        assert disjoint["status"] == "not_comparable"
        assert disjoint["rankings_allowed"] is False
        assert disjoint_checks["same_query_set"]["passed"] is False
        assert disjoint["metrics"]["ndcg@5"]["n"] == 0
        assert disjoint["metrics"]["ndcg@5"]["difference"] is None

    left_two = run_local(
        keys=("local-bm25",), query_ids=[ids[0], ids[1]], k=5, bootstrap_samples=10, name="Left two"
    )
    right_two = run_local(
        keys=("local-bm25",), query_ids=[ids[0], ids[2]], k=5, bootstrap_samples=10, name="Right two"
    )
    with RunStore(workspace) as store:
        one_shared = compare_runs(
            store,
            workspace,
            left_run_id=left_two["run_id"],
            left_provider_id="local-bm25",
            right_run_id=right_two["run_id"],
            right_provider_id="local-bm25",
        )
        checks = {check["id"]: check for check in one_shared["checks"]}
        assert one_shared["status"] == "limited"
        assert one_shared["rankings_allowed"] is False
        assert checks["same_query_set"]["passed"] is False
        assert one_shared["metrics"]["ndcg@5"]["n"] == 1


def test_unknown_estimated_cost_is_not_reported_as_zero() -> None:
    response = RetrievalResponse(
        provider_id="p",
        query_id="q",
        cost=CostObservation(amount=None, basis="estimated"),
    )
    summary = _costs_for_provider(
        [{"provider_id": "p", "status": "completed", "response": response}], "p"
    )
    assert summary["estimated_cost_usd"] is None
    assert summary["unknown_cost_queries"] == 1
    assert summary["cost_complete_for_completed_queries"] is False


def test_preflight_config_reuses_prebuilt_providers_without_rebuilding(
    workspace: Workspace, bundle: DatasetBundle, config_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = config_factory(keys=("local-bm25", "local-hybrid"), k=5)
    providers = build_providers(config, workspace=workspace, bundle=bundle)
    baseline = preflight_config(config, workspace=workspace, bundle=bundle)

    def unexpected_build(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise AssertionError("preflight_config rebuilt already supplied providers")

    monkeypatch.setattr("copilot_rag_benchmark.runner.build_providers", unexpected_build)
    reused = preflight_config(config, workspace=workspace, bundle=bundle, providers=providers)
    assert reused == baseline

    with pytest.raises(ConfigError, match="configured provider ids and order"):
        preflight_config(
            config,
            workspace=workspace,
            bundle=bundle,
            providers={"local-bm25": providers["local-bm25"]},
        )
    providers["local-bm25"].config = default_provider_config("local-hybrid")
    with pytest.raises(ConfigError, match="does not match its run configuration"):
        preflight_config(
            config,
            workspace=workspace,
            bundle=bundle,
            providers=providers,
        )


def test_run_benchmark_builds_providers_twice_and_reuses_them_for_preflight(
    workspace: Workspace,
    bundle: DatasetBundle,
    config_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import copilot_rag_benchmark.runner as runner_module

    real_build = runner_module.build_providers
    calls: list[int] = []

    def counting_build(*args: Any, **kwargs: Any) -> dict[str, Any]:
        calls.append(1)
        return real_build(*args, **kwargs)

    monkeypatch.setattr(runner_module, "build_providers", counting_build)
    config = config_factory(keys=("local-bm25", "local-hybrid"), k=5, bootstrap_samples=10)
    with RunStore(workspace) as store:
        result = run_benchmark(store=store, workspace=workspace, bundle=bundle, config=config)
    assert result["status"] == "completed"
    # One build for create_run preflight and one for execute_run; the final
    # preflight after building must reuse those instances rather than rebuild.
    assert len(calls) == 2


def test_provider_throughput_uses_only_timestamped_terminal_calls_for_its_window() -> None:
    items = [
        {
            "provider_id": "provider-a",
            "status": "completed",
            "started_at": "2026-01-01T00:00:10+00:00",
            "finished_at": "2026-01-01T00:00:11+00:00",
        },
        {
            "provider_id": "provider-a",
            "status": "failed",
            "started_at": "2026-01-01T00:00:12+00:00",
            "finished_at": "2026-01-01T00:00:14+00:00",
        },
        {
            "provider_id": "provider-a",
            "status": "completed",
            "started_at": None,
            "finished_at": "2026-01-01T00:00:20+00:00",
        },
        {
            "provider_id": "provider-b",
            "status": "completed",
            "started_at": "2026-01-01T00:00:01+00:00",
            "finished_at": "2026-01-01T00:01:00+00:00",
        },
    ]
    summary = _throughput_for_provider(items, "provider-a")
    assert summary["window_seconds"] == 4.0
    assert summary["completed_calls_in_window"] == 1
    assert summary["terminal_calls_in_window"] == 2
    assert summary["completed_calls_per_second"] == 0.25
    assert summary["terminal_calls_per_second"] == 0.5
    assert "not an intrinsic provider limit" in summary["definition"]
    unknown = _throughput_for_provider([], "provider-a")
    assert unknown["window_seconds"] is None
    assert unknown["completed_calls_per_second"] is None
    assert unknown["terminal_calls_per_second"] is None


def test_failure_breakdown_groups_by_code_class_and_retryability_without_messages() -> None:
    from types import SimpleNamespace

    items = [
        {
            "provider_id": "provider-a",
            "status": "failed",
            "error": SimpleNamespace(code="AUTH_MISSING", error_class="ProviderAuthError", retryable=False),
        },
        {
            "provider_id": "provider-a",
            "status": "failed",
            "error": SimpleNamespace(code="AUTH_MISSING", error_class="ProviderAuthError", retryable=False),
        },
        {
            "provider_id": "provider-a",
            "status": "failed",
            "error": SimpleNamespace(code="RATE_LIMITED", error_class="ProviderRateLimitError", retryable=True),
        },
        {"provider_id": "provider-a", "status": "failed", "error": None},
        {"provider_id": "provider-b", "status": "failed", "error": SimpleNamespace(code="OTHER", error_class="X", retryable=False)},
        {"provider_id": "provider-a", "status": "completed", "error": None},
    ]
    breakdown = _failure_breakdown_for_provider(items, "provider-a")
    assert breakdown["failed_calls"] == 4
    assert breakdown["categories"] == [
        {"code": "AUTH_MISSING", "error_class": "ProviderAuthError", "retryable": False, "count": 2},
        {"code": "RATE_LIMITED", "error_class": "ProviderRateLimitError", "retryable": True, "count": 1},
        {"code": "UNKNOWN_ERROR", "error_class": "UnknownError", "retryable": False, "count": 1},
    ]
    assert all("message" not in category for category in breakdown["categories"])


def test_retry_failed_refuses_nonterminal_runs_and_changed_dataset_snapshots(
    workspace, bundle, config_factory, run_local, monkeypatch
) -> None:
    query_id = bundle.queries[0].id
    pending_config = config_factory(keys=("local-bm25",), query_ids=[query_id], bootstrap_samples=5)
    with RunStore(workspace) as store:
        pending = create_run(store, workspace=workspace, bundle=bundle, config=pending_config)
        assert pending.status == "pending"
        with pytest.raises(RunStateError, match="not terminal"):
            create_retry_failed_run(store, workspace=workspace, run_id=pending.id)

    original_execute = LocalRetrievalProvider.execute

    def fail_query(self, query, *, limit: int, timeout_seconds: float):
        raise ProviderInputError("bad request", code="PROVIDER_REQUEST_REJECTED")

    monkeypatch.setattr(LocalRetrievalProvider, "execute", fail_query)
    source = run_local(
        config=config_factory(
            keys=("local-bm25",), query_ids=[query_id], max_retries=0, bootstrap_samples=5
        )
    )["run_id"]
    monkeypatch.setattr(LocalRetrievalProvider, "execute", original_execute)
    DatasetStore(workspace).save(generate_synthetic_dataset(seed=9876), replace=True)
    with RunStore(workspace) as store, pytest.raises(ConfigError, match="snapshot no longer matches"):
        create_retry_failed_run(store, workspace=workspace, run_id=source)


def test_comparison_blocks_different_relevance_thresholds(workspace, config_factory, run_local) -> None:
    left = run_local(
        config=config_factory(keys=("local-bm25",), relevance_threshold=1, bootstrap_samples=10, name="Threshold 1")
    )
    right = run_local(
        config=config_factory(keys=("local-bm25",), relevance_threshold=2, bootstrap_samples=10, name="Threshold 2")
    )
    with RunStore(workspace) as store:
        comparison = compare_runs(
            store,
            workspace,
            left_run_id=left["run_id"],
            left_provider_id="local-bm25",
            right_run_id=right["run_id"],
            right_provider_id="local-bm25",
        )
    checks = {check["id"]: check for check in comparison["checks"]}
    assert comparison["rankings_allowed"] is False
    assert comparison["status"] == "limited"
    assert checks["same_relevance_threshold"]["passed"] is False
    assert "threshold=1" in checks["same_relevance_threshold"]["detail"]
    assert "threshold=2" in checks["same_relevance_threshold"]["detail"]
    assert "relevance threshold" in checks["same_relevance_threshold"]["remediation"].lower()


def test_run_config_removes_dead_metrics_knob_but_reads_legacy_payloads(config_factory) -> None:
    from copilot_rag_benchmark.models import RunConfig

    config = config_factory()
    dumped = config.model_dump(mode="json")
    assert "metrics" not in dumped
    assert "metrics" not in RunConfig.model_json_schema()["properties"]
    legacy = {**dumped, "metrics": ["ndcg"]}
    restored = RunConfig.model_validate(legacy)
    assert restored == config
    assert "metrics" not in restored.model_dump(mode="json")


def test_build_providers_closes_earlier_providers_when_later_construction_fails(
    workspace: Workspace, bundle: DatasetBundle, config_factory, monkeypatch
) -> None:
    from types import SimpleNamespace

    config = config_factory(keys=("local-bm25", "local-hybrid"))
    first_id = config.providers[0].id
    closed: list[str] = []
    calls: list[str] = []

    def fake_create(provider_config, **_kwargs):
        calls.append(provider_config.id)
        if len(calls) == 2:
            raise ConfigError("second provider construction failed")
        return SimpleNamespace(close=lambda: closed.append(provider_config.id))

    monkeypatch.setattr("copilot_rag_benchmark.runner.create_provider", fake_create)
    with pytest.raises(ConfigError, match="second provider construction failed"):
        build_providers(config, workspace=workspace, bundle=bundle)
    assert calls == [provider.id for provider in config.providers]
    assert closed == [first_id]


def test_preflight_closes_only_providers_it_constructed(
    workspace: Workspace, bundle: DatasetBundle, config_factory, monkeypatch
) -> None:
    config = config_factory(keys=("local-bm25",))
    closed: list[str] = []
    monkeypatch.setattr(LocalRetrievalProvider, "close", lambda self: closed.append(self.config.id))
    preflight_config(config, workspace=workspace, bundle=bundle)
    assert closed == [config.providers[0].id]
    closed.clear()
    providers = build_providers(config, workspace=workspace, bundle=bundle)
    preflight_config(config, workspace=workspace, bundle=bundle, providers=providers)
    assert closed == []
    for provider in providers.values():
        provider.close()



def test_duplicate_resume_with_external_lease_is_contention_not_worker_failure(
    workspace: Workspace, bundle, config_factory
) -> None:
    config = config_factory(keys=("local-bm25",), query_ids=[bundle.queries[0].id], k=5)
    with RunStore(workspace) as store:
        record = create_run(store, workspace=workspace, bundle=bundle, config=config)
        assert store.acquire_run_lease(record.id, "external-owner", ttl_seconds=60.0)
        store.set_run_status(record.id, "running", allowed_from={"pending"}, event="test_owner_started")
    manager = JobManager(workspace, max_workers=1)
    try:
        with pytest.raises(ConflictError, match="active execution owner"):
            manager.submit(record.id)
        with RunStore(workspace) as store:
            current = store.require_run(record.id)
            assert current.status == "running"
            assert store.lease_owner(record.id) == "external-owner"
            assert all(event["kind"] != "job_failed" for event in store.events(record.id))
    finally:
        manager.shutdown()


def test_cancel_is_atomic_after_owner_lease_expires_and_repeat_is_idempotent(
    workspace: Workspace, bundle, config_factory
) -> None:
    config = config_factory(keys=("local-bm25",), query_ids=[bundle.queries[0].id, bundle.queries[1].id], k=5)
    with RunStore(workspace) as store:
        record = create_run(store, workspace=workspace, bundle=bundle, config=config)
        store.set_run_status(record.id, "running", allowed_from={"pending"}, event="test_owner_started")
        # Simulate an owner that requested cancellation and then died, leaving a
        # cancelling run and its items pending with an expired lease.
        store.acquire_run_lease(record.id, "dead-owner", ttl_seconds=-1.0)
        store.set_run_status(record.id, "cancelling", allowed_from={"running"}, event="cancel_requested")
        assert store.counts(record.id)["pending"] == 2
        recovered = cancel_run(store, record.id)
        assert recovered.status == "cancelled"
        counts = store.counts(record.id)
        assert counts["pending"] == 0 and counts["running"] == 0 and counts["cancelled"] == 2
        terminal = [event for event in store.events(record.id) if event["kind"] == "cancelled"]
        assert len(terminal) == 1 and terminal[0]["payload"]["ownerless_recovery"] is True
        # Repeating the retry neither changes the run nor appends another terminal event.
        assert cancel_run(store, record.id).status == "cancelled"
        assert len([event for event in store.events(record.id) if event["kind"] == "cancelled"]) == 1


def test_cancel_with_live_owner_waits_for_owner_then_recovers_after_expiry(
    workspace: Workspace, bundle, config_factory
) -> None:
    config = config_factory(keys=("local-bm25",), query_ids=[bundle.queries[0].id], k=5)
    with RunStore(workspace) as store:
        record = create_run(store, workspace=workspace, bundle=bundle, config=config)
        store.set_run_status(record.id, "running", allowed_from={"pending"}, event="test_owner_started")
        assert store.acquire_run_lease(record.id, "live-owner", ttl_seconds=60.0)
        requested = cancel_run(store, record.id)
        assert requested.status == "cancelling"
        assert store.counts(record.id)["pending"] == 1
        assert store.lease_owner(record.id) == "live-owner"
        assert all(event["kind"] != "cancelled" for event in store.events(record.id))
        # The owner's death is modeled by replacing its live lease with an
        # expired one; the retry must now finalize atomically.
        store.release_run_lease(record.id, "live-owner")
        store.acquire_run_lease(record.id, "dead-owner", ttl_seconds=-1.0)
        assert cancel_run(store, record.id).status == "cancelled"
        assert store.counts(record.id)["pending"] == 0


def test_resume_uses_item_index_without_decoding_payloads(
    workspace: Workspace, bundle, config_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = config_factory(keys=("local-bm25",), query_ids=[bundle.queries[0].id], k=5)
    with RunStore(workspace) as store:
        record = create_run(store, workspace=workspace, bundle=bundle, config=config)
        monkeypatch.setattr(
            RunStore, "items", lambda self, run_id: (_ for _ in ()).throw(AssertionError("full items decoded"))
        )
        result = execute_run(store=store, workspace=workspace, run_id=record.id)
        assert result["status"] == "completed"

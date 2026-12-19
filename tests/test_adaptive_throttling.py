"""Adaptive per-provider concurrency and capacity-aware durable claiming."""

from __future__ import annotations

import threading
import time

import pytest

from copilot_rag_benchmark.errors import ProviderRateLimitError
from copilot_rag_benchmark.models import Query
from copilot_rag_benchmark.providers.local_rag import LocalRetrievalProvider
from copilot_rag_benchmark.runner import create_run, execute_run
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.throttling import AdaptiveProviderLimiter
from copilot_rag_benchmark.workspace import Workspace


def test_limiter_halves_on_throttle_and_recovers_additively_for_only_that_provider() -> None:
    limiter = AdaptiveProviderLimiter(["graph", "copilot"], max_concurrency=4)
    assert limiter.snapshot()["graph"]["limit"] == 4
    assert limiter.note_throttle("graph") == 2
    assert limiter.note_throttle("graph") == 1
    assert limiter.note_throttle("graph") == 1
    assert limiter.limit_for("copilot") == 4
    assert limiter.note_success("graph") == 1
    assert limiter.note_success("graph") == 2
    assert limiter.limit_for("graph") == 2
    for _ in range(4):
        limiter.note_success("graph")
    assert limiter.limit_for("graph") == 3
    for _ in range(6):
        limiter.note_success("graph")
    assert limiter.limit_for("graph") == 4
    assert limiter.note_success("graph") == 4
    assert limiter.snapshot()["graph"]["throttle_events"] == 3
    assert limiter.snapshot()["copilot"]["throttle_events"] == 0


def test_claim_items_skips_provider_at_capacity_without_blocking_other_work(
    workspace: Workspace, bundle, config_factory
) -> None:
    config = config_factory(
        keys=("local-bm25", "local-hybrid"),
        query_ids=[bundle.queries[0].id, bundle.queries[1].id],
        k=5,
    )
    with RunStore(workspace) as store:
        record = create_run(store, workspace=workspace, bundle=bundle, config=config)
        claimed = store.claim_items(
            record.id, 5, provider_capacities={"local-bm25": 0, "local-hybrid": 10}
        )
        assert len(claimed) == 2
        assert {item["provider_id"] for item in claimed} == {"local-hybrid"}
        later = store.claim_items(record.id, 5, provider_capacities={"local-bm25": 2})
        assert len(later) == 2
        assert {item["provider_id"] for item in later} == {"local-bm25"}
        assert store.claim_items(record.id, 5) == []


def test_runner_limits_new_work_after_throttling_without_aborting_inflight_calls(
    workspace: Workspace, bundle, config_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    query_ids = [query.id for query in bundle.queries[:10]]
    config = config_factory(
        keys=("local-bm25",),
        query_ids=query_ids,
        k=5,
        concurrency=4,
        max_retries=0,
        backoff_seconds=0.0,
        bootstrap_samples=10,
    )
    lock = threading.Lock()
    active = 0
    started = 0
    max_active_after_first_wave = 0
    observed: list[int] = []

    def always_throttled(self, query: Query, *, limit: int, timeout_seconds: float):
        nonlocal active, started, max_active_after_first_wave
        with lock:
            active += 1
            started += 1
            call_number = started
            if call_number > 4:
                max_active_after_first_wave = max(max_active_after_first_wave, active)
            observed.append(active)
        try:
            time.sleep(0.03)
            raise ProviderRateLimitError("throttled by test provider", retry_after_seconds=0.0)
        finally:
            with lock:
                active -= 1

    monkeypatch.setattr(LocalRetrievalProvider, "execute", always_throttled)
    with RunStore(workspace) as store:
        record = create_run(store, workspace=workspace, bundle=bundle, config=config)
        result = execute_run(store=store, workspace=workspace, run_id=record.id)
        assert result["status"] == "failed"
        assert result["worker_errors"] == []
        assert result["counts"]["failed"] == 10
        assert result["counts"]["cancelled"] == 0
        assert max(observed) <= 4
        assert max_active_after_first_wave == 1

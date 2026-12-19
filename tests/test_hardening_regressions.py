"""Regression tests for lifecycle, provenance, export integrity, and privacy boundaries."""

from __future__ import annotations

import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from pathlib import Path
from typing import Any

import pytest

from copilot_rag_benchmark.analysis import build_run_detail
from copilot_rag_benchmark.config import (
    DEFAULT_CONFIG_TOML,
    load_workspace_config,
    require_external_content_upload,
)
from copilot_rag_benchmark.datasets import (
    DatasetStore,
    content_sha256,
    dataset_manifest_sha256,
    load_any_dataset,
    write_export,
)
from copilot_rag_benchmark.errors import ConfigError, DatasetValidationError, RunStateError
from copilot_rag_benchmark.models import (
    AccessContext,
    DatasetBundle,
    DatasetManifest,
    Document,
    Query,
    RelevanceJudgment,
)
from copilot_rag_benchmark.providers.graph_search import graph_capabilities
from copilot_rag_benchmark.providers.http import (
    UrllibTransport,
    _read_bounded_response,
    parse_retry_after,
    redact_sensitive_text,
    safe_error_message,
)
from copilot_rag_benchmark.providers.local_rag import LocalRetrievalProvider
from copilot_rag_benchmark.providers.microsoft_common import clean_display_text, resolve_token
from copilot_rag_benchmark.providers.registry import default_provider_config
from copilot_rag_benchmark.reporting import _csv_safe_cell
from copilot_rag_benchmark.runner import cancel_run, create_run, execute_run, run_benchmark
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.util import redact_mapping
from copilot_rag_benchmark.workspace import Workspace


def _bundle() -> DatasetBundle:
    return DatasetBundle(
        manifest=DatasetManifest(
            id="hardening",
            version="1.0.0",
            name="Hardening dataset",
            synthetic=True,
            source="synthetic-test-generator",
        ),
        documents=[
            Document(id="d0", title="Travel", text="travel expense reimbursement", metadata={"department": "Finance"}),
            Document(
                id="d1",
                title="Security",
                text="security visitor policy",
                allowed_principals=["group:security"],
                metadata={"department": "Security"},
            ),
        ],
        queries=[
            Query(id="q0", text="travel expense", expected_answer="Use economy travel."),
            Query(
                id="q1",
                text="security visitor",
                filters={"department": "Security"},
                access_context=AccessContext(principal="alice", groups=["group:security"]),
                expected_answer="Visitors need a badge.",
            ),
        ],
        judgments=[
            RelevanceJudgment(query_id="q0", document_id="d0", grade=2),
            RelevanceJudgment(query_id="q1", document_id="d1", grade=1),
        ],
    )


def _workspace(tmp_path: Path) -> tuple[Workspace, DatasetBundle]:
    workspace = Workspace(tmp_path / "workspace")
    workspace.initialize()
    bundle = _bundle()
    DatasetStore(workspace).save(bundle)
    return workspace, bundle


def _config(bundle: DatasetBundle, **overrides: Any):
    from copilot_rag_benchmark.models import RunConfig

    values: dict[str, Any] = {
        "name": "Hardening run",
        "dataset_id": bundle.manifest.id,
        "dataset_version": bundle.manifest.version,
        "dataset_sha256": content_sha256(bundle),
        "providers": [default_provider_config("local-bm25")],
        "k": 5,
        "concurrency": 1,
        "max_retries": 0,
        "backoff_seconds": 0.0,
        "timeout_seconds": 2.0,
        "bootstrap_samples": 50,
        "seed": 20260717,
    }
    values.update(overrides)
    return RunConfig(**values)


def test_second_executor_is_refused_by_cross_process_lease(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace, bundle = _workspace(tmp_path)
    entered = threading.Event()
    release = threading.Event()
    original = LocalRetrievalProvider.execute
    calls: list[str] = []

    def slow_execute(self, query, *, limit, timeout_seconds):
        calls.append(query.id)
        entered.set()
        assert release.wait(5), "test did not release the provider call"
        return original(self, query, limit=limit, timeout_seconds=timeout_seconds)

    monkeypatch.setattr(LocalRetrievalProvider, "execute", slow_execute)
    with RunStore(workspace) as store:
        record = create_run(
            store, workspace=workspace, bundle=bundle, config=_config(bundle)
        )
    result: dict[str, Any] = {}

    def first_worker() -> None:
        with RunStore(workspace) as store:
            result.update(execute_run(store=store, workspace=workspace, run_id=record.id))

    thread = threading.Thread(target=first_worker)
    thread.start()
    assert entered.wait(5)
    with RunStore(workspace) as other, pytest.raises(RunStateError, match="active execution owner"):
        execute_run(store=other, workspace=workspace, run_id=record.id)
    release.set()
    thread.join(timeout=10)
    assert not thread.is_alive()
    assert result["status"] == "completed"
    assert sorted(calls) == ["q0", "q1"]
    with RunStore(workspace) as store:
        assert store.lease_owner(record.id) is None
        assert store.counts(record.id)["completed"] == 2


def test_cancel_wins_finalization_after_all_calls_completed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace, bundle = _workspace(tmp_path)
    release_last = threading.Event()
    entered_last = threading.Event()
    original = LocalRetrievalProvider.execute

    def slow_last(self, query, *, limit, timeout_seconds):
        if query.id == "q1":
            entered_last.set()
            assert release_last.wait(5), "test did not release the final call"
        return original(self, query, limit=limit, timeout_seconds=timeout_seconds)

    monkeypatch.setattr(LocalRetrievalProvider, "execute", slow_last)
    with RunStore(workspace) as store:
        record = create_run(
            store, workspace=workspace, bundle=bundle, config=_config(bundle)
        )
    result: dict[str, Any] = {}

    def worker() -> None:
        with RunStore(workspace) as store:
            result.update(execute_run(store=store, workspace=workspace, run_id=record.id))

    thread = threading.Thread(target=worker)
    thread.start()
    assert entered_last.wait(5)
    with RunStore(workspace) as other:
        requested = cancel_run(other, record.id)
        assert requested.status == "cancelling"
    release_last.set()
    thread.join(timeout=10)
    assert not thread.is_alive()
    assert result["status"] == "cancelled"
    with RunStore(workspace) as store:
        final = store.require_run(record.id)
        assert final.status == "cancelled"
        assert final.finished_at is not None
        assert store.counts(record.id)["completed"] == 2
        assert store.lease_owner(record.id) is None


def test_orphaned_running_run_cancel_settles_without_a_live_worker(tmp_path: Path) -> None:
    workspace, bundle = _workspace(tmp_path)
    with RunStore(workspace) as store:
        record = create_run(store, workspace=workspace, bundle=bundle, config=_config(bundle))
        store.set_run_status(record.id, "running", allowed_from={"pending"})
        assert store.lease_owner(record.id) is None
        cancelled = cancel_run(store, record.id)
        assert cancelled.status == "cancelled"
        assert store.counts(record.id)["cancelled"] == 2


def test_checkpoint_persistence_error_pauses_and_resumes_instead_of_failing_item(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace, bundle = _workspace(tmp_path)
    with RunStore(workspace) as store:
        real_complete = store.complete_item
        state = {"fail_once": True}

        def flaky_complete(*args: Any, **kwargs: Any) -> bool:
            if state["fail_once"]:
                state["fail_once"] = False
                raise sqlite3.OperationalError("database is locked")
            return real_complete(*args, **kwargs)

        monkeypatch.setattr(store, "complete_item", flaky_complete)
        paused = run_benchmark(
            store=store,
            workspace=workspace,
            bundle=bundle,
            config=_config(bundle, name="Checkpoint failure"),
        )
        assert paused["status"] == "paused"
        assert paused["worker_errors"]
        assert store.counts(paused["run_id"])["failed"] == 0
        assert store.lease_owner(paused["run_id"]) is None
        detail = build_run_detail(store, workspace, paused["run_id"], include_queries=False)
        assert detail["comparability"]["rankings_allowed"] is False
        run_completeness = next(
            check for check in detail["comparability"]["checks"] if check["id"] == "run_completeness"
        )
        assert run_completeness["passed"] is False

        monkeypatch.setattr(store, "complete_item", real_complete)
        resumed = execute_run(store=store, workspace=workspace, run_id=paused["run_id"])
        assert resumed["status"] == "completed"
        assert store.counts(paused["run_id"]) == {
            "pending": 0,
            "running": 0,
            "completed": 2,
            "failed": 0,
            "cancelled": 0,
            "total": 2,
        }


def test_manifest_provenance_is_frozen_and_metric_version_is_recorded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    workspace, bundle = _workspace(tmp_path)
    with RunStore(workspace) as store:
        result = run_benchmark(
            store=store, workspace=workspace, bundle=bundle, config=_config(bundle)
        )
        record = store.require_run(result["run_id"])
        assert record.config.metric_version == "2.0"
        assert record.config.dataset_manifest_sha256 == dataset_manifest_sha256(bundle)
        rewritten = bundle.model_copy(
            update={
                "manifest": bundle.manifest.model_copy(
                    update={
                        "synthetic": False,
                        "source": "rewritten-enterprise-source",
                        "name": "Rewritten provenance",
                    }
                )
            }
        )
        DatasetStore(workspace).save(rewritten, replace=True)
        with pytest.raises(ConfigError, match="manifest/provenance"):
            build_run_detail(store, workspace, result["run_id"], include_queries=False)


@pytest.mark.parametrize("format_name", ["beir", "csv", "parquet"])
def test_portable_exports_preserve_synthetic_provenance_and_structured_fields(
    tmp_path: Path, format_name: str
) -> None:
    bundle = _bundle()
    output = tmp_path / format_name
    write_export(output, bundle, format_name)  # type: ignore[arg-type]
    loaded = load_any_dataset(
        output, dataset_id="hardening", version="1.0.0", name="Reimported"
    )
    assert content_sha256(loaded) == content_sha256(bundle)
    assert loaded.manifest.synthetic is True
    assert loaded.manifest.source == "synthetic-test-generator"
    assert loaded.queries[1].filters == {"department": "Security"}
    assert loaded.queries[1].access_context == AccessContext(
        principal="alice", groups=["group:security"]
    )
    assert loaded.queries[0].expected_answer == "Use economy travel."
    assert loaded.documents[1].allowed_principals == ["group:security"]


def test_parquet_native_empty_acl_keeps_deny_all_and_malformed_evidence_is_typed_error(
    tmp_path: Path,
) -> None:
    pyarrow = pytest.importorskip("pyarrow")
    pyarrow_parquet = pytest.importorskip("pyarrow.parquet")
    from copilot_rag_benchmark.models import SupportingEvidence

    bundle = _bundle().model_copy(
        update={
            "documents": [
                Document(id="d0", title="A", text="alpha", allowed_principals=["alice"]),
                Document(id="d1", title="B", text="beta", allowed_principals=[]),
            ],
            "queries": [
                Query(
                    id="q0",
                    text="alpha",
                    supporting_evidence=[SupportingEvidence(document_id="d0", passage="alpha")],
                )
            ],
            "judgments": [RelevanceJudgment(query_id="q0", document_id="d0", grade=1)],
        }
    )
    output = tmp_path / "parquet-edge"
    write_export(output, bundle, "parquet")
    table = pyarrow_parquet.read_table(output / "documents.parquet")
    table = table.set_column(
        table.schema.get_field_index("allowed_principals_json"),
        "allowed_principals_json",
        pyarrow.array([["alice"], []], type=pyarrow.list_(pyarrow.string())),
    )
    pyarrow_parquet.write_table(table, output / "documents.parquet")
    loaded = load_any_dataset(output, dataset_id="edge", version="1.0.0")
    assert loaded.documents[0].allowed_principals == ["alice"]
    assert loaded.documents[1].allowed_principals == []

    query_table = pyarrow_parquet.read_table(output / "queries.parquet")
    query_table = query_table.set_column(
        query_table.schema.get_field_index("supporting_evidence_json"),
        "supporting_evidence_json",
        pyarrow.array(["5"]),
    )
    pyarrow_parquet.write_table(query_table, output / "queries.parquet")
    with pytest.raises(DatasetValidationError, match="JSON array"):
        load_any_dataset(output, dataset_id="edge", version="1.0.0")


def test_concurrent_dataset_replace_never_exposes_missing_version(tmp_path: Path) -> None:
    workspace, first = _workspace(tmp_path)
    store = DatasetStore(workspace)
    second = first.model_copy(
        update={
            "queries": [
                first.queries[0].model_copy(update={"text": "alternate travel query"}),
                first.queries[1],
            ]
        }
    )
    errors: list[BaseException] = []

    def writer(bundle: DatasetBundle) -> None:
        try:
            for _ in range(8):
                store.save(bundle, replace=True)
        except BaseException as exc:  # noqa: BLE001 - captured for assertion
            errors.append(exc)

    def reader() -> None:
        try:
            for _ in range(40):
                assert len(store.load("hardening", "1.0.0").queries) == 2
        except BaseException as exc:  # noqa: BLE001 - captured for assertion
            errors.append(exc)

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [
            pool.submit(writer, first),
            pool.submit(writer, second),
            pool.submit(reader),
        ]
        for future in futures:
            future.result()
    assert errors == []


def test_redaction_handles_camel_case_nested_lists_and_csv_formula_prefixes() -> None:
    redacted = redact_mapping(
        {
            "clientSecret": "x",
            "accessToken": "y",
            "refreshToken": "z",
            "secret": "s",
            "apiKey": "k",
            "token": "t",
            "token_env": "COPILOT_RAG_GRAPH_TOKEN",
            "nested": [{"accessToken": "n"}, [{"clientSecret": "m"}]],
        }
    )
    for key in ("clientSecret", "accessToken", "refreshToken", "secret", "apiKey", "token"):
        assert redacted[key] == "[REDACTED]"
    assert redacted["token_env"] == "COPILOT_RAG_GRAPH_TOKEN"
    assert redacted["nested"][0]["accessToken"] == "[REDACTED]"
    assert redacted["nested"][1][0]["clientSecret"] == "[REDACTED]"
    for value in ("=1+1", "+cmd", "-2", "@SUM(A1)", "  =1+1", "\t=1", "\n=1"):
        assert _csv_safe_cell(value) == "'" + value
    assert _csv_safe_cell("ordinary") == "ordinary"


def test_clean_display_text_only_strips_allowlisted_highlight_tags() -> None:
    assert clean_display_text("if a < b and c > d then e") == "if a < b and c > d then e"
    assert clean_display_text("<b>bold</b> and <mark>marked</mark>") == "bold and marked"
    assert "<script>alert(1)</script>" in clean_display_text("<script>alert(1)</script>")


def test_workspace_upload_policy_defaults_deny_remote_and_requires_opt_in(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path / "privacy")
    workspace.initialize()
    assert load_workspace_config(workspace.root).privacy.allow_external_content_upload is False
    with pytest.raises(ConfigError, match="External content upload is disabled"):
        require_external_content_upload(workspace.root)
    workspace.config_path.write_text(
        DEFAULT_CONFIG_TOML.replace(
            "allow_external_content_upload = false",
            "allow_external_content_upload = true",
        ),
        encoding="utf-8",
    )
    require_external_content_upload(workspace.root)


def test_free_form_redaction_covers_auth_schemes_camel_case_and_quoted_secrets() -> None:
    bearer = "eyJhbGciOiJSUzI1NiJ9.c2VjcmV0LXRva2Vu.LONG_SIGNATURE"
    basic = "dXNlcjpwYXNzd29yZA=="
    text = (
        f"Authorization: Bearer {bearer}; retry with Basic {basic}; "
        'clientSecret: "a quoted client secret", accessToken=access-value apiKey: api-value '
        "token_env=COPILOT_RAG_GRAPH_TOKEN"
    )
    redacted = redact_sensitive_text(text)
    for secret in (bearer, basic, "a quoted client secret", "access-value", "api-value"):
        assert secret not in redacted
    assert "token_env=COPILOT_RAG_GRAPH_TOKEN" in redacted
    assert redacted.count("[REDACTED]") >= 5

    long_message = "x" * 280 + " Bearer " + bearer
    body = ('{"error":{"message":' + repr(long_message).replace("'", '"') + "}}").encode()
    safe = safe_error_message(body)
    assert len(safe) <= 300
    assert bearer not in safe
    assert "Bearer [REDACTED]" in safe


def test_retry_after_supports_seconds_http_dates_and_past_dates() -> None:
    assert parse_retry_after({"Retry-After": "3.5"}) == 3.5
    future = format_datetime(datetime.now(UTC) + timedelta(seconds=10), usegmt=True)
    delay = parse_retry_after({"retry-after": future})
    assert delay is not None
    assert 8.0 <= delay <= 10.5
    past = format_datetime(datetime.now(UTC) - timedelta(seconds=10), usegmt=True)
    assert parse_retry_after({"retry-after": past}) == 0.0
    assert parse_retry_after({"retry-after": "not-a-date"}) is None
    assert parse_retry_after({}) is None


def test_bounded_response_sets_remaining_socket_timeout_for_each_read() -> None:
    timeouts: list[float] = []

    class Sock:
        def settimeout(self, value: float) -> None:
            timeouts.append(value)

    class Raw:
        _sock = Sock()

    class Fp:
        raw = Raw()

    class Stream:
        fp = Fp()
        chunks = [b"hello", b""]

        def read(self, _size: int) -> bytes:
            return self.chunks.pop(0)

    assert _read_bounded_response(Stream(), deadline=time.monotonic() + 0.5) == b"hello"
    assert len(timeouts) == 2
    assert all(0 < value <= 0.5 for value in timeouts)


def test_token_resolution_binds_keyring_fallback_to_the_default_provider_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from copilot_rag_benchmark import auth

    monkeypatch.delenv("CUSTOM_GRAPH_TOKEN", raising=False)
    monkeypatch.delenv("COPILOT_RAG_GRAPH_TOKEN", raising=False)
    monkeypatch.delenv("COPILOT_RAG_WORKIQ_TOKEN", raising=False)
    requests: list[str] = []

    def fake_keyring(provider: str) -> dict[str, str] | None:
        requests.append(provider)
        if provider == "graph":
            return {"access_token": "keyring-graph-token"}
        return None

    monkeypatch.setattr(auth, "load_tokens_from_keyring", fake_keyring)
    assert resolve_token("CUSTOM_GRAPH_TOKEN", provider="graph") is None
    assert requests == []
    assert resolve_token("COPILOT_RAG_WORKIQ_TOKEN", provider="workiq") is None
    assert resolve_token("COPILOT_RAG_GRAPH_TOKEN", provider="graph") == "keyring-graph-token"
    assert requests == ["workiq", "graph"]


def test_declared_unsupported_capabilities_match_implementation() -> None:
    assert graph_capabilities(provider_id="graph-search").pagination is False
    assert not hasattr(RunStore, "reset_failed_items")


def test_http_error_body_reset_preserves_http_status(monkeypatch: pytest.MonkeyPatch) -> None:
    import urllib.error
    import urllib.request

    class ResettingBody:
        fp = None

        def read(self, _size: int) -> bytes:
            raise ConnectionResetError(54, "reset during error body")

        def close(self) -> None:
            return None

    class ResettingOpener:
        def open(self, request: Any, timeout: float) -> Any:
            raise urllib.error.HTTPError(request.full_url, 302, "Found", {}, ResettingBody())

    monkeypatch.setattr(urllib.request, "build_opener", lambda *_args: ResettingOpener())
    response = UrllibTransport().request(
        "POST", "http://127.0.0.1:9/redirect", json_body={"x": 1}, timeout=2.0
    )
    assert response.status == 302
    assert response.body == b""


def test_idempotency_claim_is_atomic_and_survives_reopen(workspace: Workspace) -> None:
    from datetime import UTC, datetime, timedelta

    from copilot_rag_benchmark.store import IDEMPOTENCY_CLAIM_TTL_SECONDS

    scope, key, digest = "benchmarks", "atomic-claim-001", "a" * 64
    with RunStore(workspace) as store:
        assert store.get_idempotency_response(scope, key) is None
        outcome, token = store.claim_idempotency_request(scope, key, digest)
        assert outcome == "claimed" and token
        assert store.claim_idempotency_request(scope, key, digest)[0] == "in_progress"
        assert store.claim_idempotency_request(scope, key, "b" * 64)[0] == "conflict"
        assert store.get_idempotency_response(scope, key) is None
        response = {"ok": True, "run_id": "run-idempotent", "job_id": "job-1"}
        store.complete_idempotency_request(scope, key, digest, token, 202, response)
        assert store.get_idempotency_response(scope, key) == (digest, 202, response)
        assert store.claim_idempotency_request(scope, key, digest)[0] == "replay"
        assert store.claim_idempotency_request(scope, key, "b" * 64)[0] == "conflict"
    with RunStore(workspace) as reopened:
        assert reopened.claim_idempotency_request(scope, key, digest)[0] == "replay"
        assert reopened.get_idempotency_response(scope, key)[1:] == (202, response)
        pending_key, pending_digest = "releasable-claim-001", "c" * 64
        outcome, token = reopened.claim_idempotency_request(scope, pending_key, pending_digest)
        assert outcome == "claimed" and token
        stale_now = datetime.now(UTC) + timedelta(seconds=IDEMPOTENCY_CLAIM_TTL_SECONDS + 1)
        outcome, fresh_token = reopened.claim_idempotency_request(
            scope, pending_key, pending_digest, now=stale_now
        )
        assert outcome == "claimed" and fresh_token != token
        with pytest.raises(RunStateError):
            reopened.complete_idempotency_request(scope, pending_key, pending_digest, token, 202, response)
        reopened.release_idempotency_request(scope, pending_key, pending_digest, token)
        assert reopened.claim_idempotency_request(scope, pending_key, pending_digest, now=stale_now)[0] == "in_progress"
        reopened.complete_idempotency_request(
            scope, pending_key, pending_digest, fresh_token, 202, response
        )
        assert reopened.claim_idempotency_request(scope, pending_key, pending_digest, now=stale_now)[0] == "replay"

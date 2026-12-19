"""Comparability is a gate on interpretation, not a decorative badge."""

from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from copilot_rag_benchmark.comparability import collect_filter_errors, evaluate_comparability
from copilot_rag_benchmark.datasets import content_sha256, validate_bundle
from copilot_rag_benchmark.models import (
    AccessContext,
    DatasetBundle,
    DatasetManifest,
    Document,
    ProviderConfig,
    Query,
    RelevanceJudgment,
    RunConfig,
)
from copilot_rag_benchmark.providers import create_provider
from copilot_rag_benchmark.providers.registry import default_provider_config
from copilot_rag_benchmark.workspace import Workspace


def _checks(report: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {check["id"]: check for check in report["checks"]}


def _evaluate(config: RunConfig, bundle, caps: list[Any], filter_errors: dict[str, list[str]] | None = None) -> dict[str, Any]:
    return evaluate_comparability(
        config=config,
        bundle=bundle,
        capabilities=caps,
        filter_errors=filter_errors or {},
    )


def test_comparability_gate_with_real_providers(workspace: Workspace, config_factory, bundle) -> None:
    from copilot_rag_benchmark.runner import preflight_config

    config = config_factory(keys=("local-bm25", "local-hybrid"), k=5)
    preflight = preflight_config(config, workspace=workspace, bundle=bundle)
    report = preflight["comparability"]
    assert preflight["can_run"] is True
    assert preflight["expected_calls"] == 54
    assert preflight["query_count"] == 27
    assert preflight["provider_count"] == 2
    assert report["status"] == "comparable"
    assert report["rankings_allowed"] is True
    assert report["cross_provider"] is True
    by_id = _checks(report)
    assert len(by_id) == 12
    assert all(check["passed"] for check in by_id.values())
    assert by_id["result_unit"]["detail"] == "All providers return document-level results."
    assert by_id["filter_support"]["passed"] is True
    assert by_id["filter_support"]["detail"].startswith("All 2 filtered query filter sets")
    assert by_id["synthetic_data"]["passed"] is True
    assert "synthetic" in by_id["synthetic_data"]["detail"].lower()
    assert by_id["ranking_semantics"]["passed"] is True
    assert by_id["ranking_semantics"]["severity"] == "pass"
    assert by_id["score_semantics"]["impact"] == "informational"
    assert "synthetic" in report["summary"].lower()

    # A single-provider run never implies a cross-provider league table.
    single = preflight_config(config_factory(keys=("local-bm25",), k=5), workspace=workspace, bundle=bundle)
    assert single["comparability"]["cross_provider"] is False
    assert single["comparability"]["status"] == "comparable"
    assert "Single-provider" in single["comparability"]["summary"]
    assert single["expected_calls"] == 27


def test_result_limit_and_filter_failures_block_the_run(
    workspace: Workspace, config_factory, bundle
) -> None:
    from copilot_rag_benchmark.runner import preflight_config

    config = config_factory(keys=("local-bm25",), k=26)
    provider = create_provider(config.providers[0], workspace=workspace, bundle=bundle)
    copilot_config = default_provider_config("copilot-retrieval")
    configs = config.providers + [copilot_config]
    limited_config = config.model_copy(update={"providers": configs})
    caps = [provider.capabilities, create_provider(copilot_config, workspace=workspace, bundle=bundle).capabilities]
    report = _evaluate(limited_config, bundle, caps)
    by_id = _checks(report)
    assert by_id["result_limit"]["passed"] is False
    assert by_id["result_limit"]["severity"] == "blocker"
    assert "top-25" in by_id["result_limit"]["detail"]
    assert report["rankings_allowed"] is False
    assert report["status"] == "not_comparable"
    assert report["blockers"]
    # Copilot also cannot express every synthetic canonical filter; an
    # unexpressible filter is a blocker and never silently dropped.
    filter_errors = {"copilot-retrieval": ["query q-filter: [UNSUPPORTED_FILTERS] canonical filter"]}
    report = _evaluate(limited_config, bundle, caps, filter_errors=filter_errors)
    assert _checks(report)["filter_support"]["passed"] is False
    assert "copilot-retrieval" in _checks(report)["filter_support"]["detail"]

    preflight = preflight_config(config, workspace=workspace, bundle=bundle)
    preflight["comparability"]["checks"]  # local-only run is runnable at k=26
    assert preflight["can_run"] is True
    import pytest as _pytest

    from copilot_rag_benchmark.errors import ConfigError
    from copilot_rag_benchmark.runner import create_run
    from copilot_rag_benchmark.store import RunStore

    with RunStore(workspace) as store, _pytest.raises(ConfigError, match="cannot run as requested"):
        create_run(store, workspace=workspace, bundle=bundle, config=limited_config)


def test_result_unit_mismatch_blocks_rankings(workspace: Workspace, config_factory, bundle) -> None:
    config = config_factory(keys=("local-bm25", "local-hybrid"), k=5)
    caps = [create_provider(p, workspace=workspace, bundle=bundle).capabilities for p in config.providers]
    caps[1] = caps[1].model_copy(update={"result_unit": "passage"})
    report = _evaluate(config, bundle, caps)
    check = _checks(report)["result_unit"]
    assert check["passed"] is False
    assert check["impact"] == "blocks_ranking"
    assert "Result units differ" in check["detail"]
    assert "Document-level qrels do not establish passage-level correctness" in check["detail"]
    assert report["rankings_allowed"] is False
    assert report["status"] == "limited"


def test_unverified_access_context_and_missing_corpus_binding_block(workspace: Workspace, config_factory, bundle) -> None:
    config = config_factory(keys=("local-bm25",), k=5)
    base_caps = create_provider(config.providers[0], workspace=workspace, bundle=bundle).capabilities
    remote_config = ProviderConfig(
        id="remote-copilot",
        provider="copilot-retrieval",
        name="Remote Copilot",
        execution_mode="live",
        indexing_status="unknown",
    )
    config = config.model_copy(update={"providers": [*config.providers, remote_config]})
    remote_caps = base_caps.model_copy(
        update={
            "provider_id": "remote-copilot",
            "family": "microsoft-365",
            "permission_trimming": "provider",
            "max_top_k": 25,
            "maturity": "preview",
        }
    )
    report = _evaluate(config, bundle, [base_caps, remote_caps])
    checks = _checks(report)
    assert checks["access_context"]["passed"] is False
    assert "cannot verify" in checks["access_context"]["detail"]
    assert checks["corpus_binding"]["passed"] is False
    assert "indexing_status is 'unknown'" in checks["corpus_binding"]["detail"]
    assert "not declared" in checks["corpus_binding"]["detail"]
    assert checks["index_freshness"]["passed"] is False
    assert "unspecified" in checks["index_freshness"]["detail"]
    assert report["rankings_allowed"] is False
    assert report["status"] == "limited"
    assert report["cross_provider"] is True


def test_fixture_execution_is_never_a_live_comparison(workspace: Workspace, config_factory, bundle) -> None:
    config = config_factory(keys=("local-bm25",), k=5)
    fixture = ProviderConfig(
        id="copilot-fixture",
        provider="copilot-retrieval",
        name="Copilot fixture",
        execution_mode="fixture",
        corpus_binding=config.dataset_sha256,
        indexing_status="complete",
    )
    run_config = config.model_copy(update={"providers": [*config.providers, fixture]})
    caps = [create_provider(config.providers[0], workspace=workspace, bundle=bundle).capabilities]
    caps.append(
        caps[0].model_copy(
            update={
                "provider_id": "copilot-fixture",
                "family": "microsoft-365",
                "permission_trimming": "provider",
                "max_top_k": 25,
                "maturity": "fixture",
            }
        )
    )
    report = _evaluate(run_config, bundle, caps)
    check = _checks(report)["fixture_execution"]
    assert check["passed"] is False
    assert "copilot-fixture" in check["detail"]
    assert "Recorded responses validate adapter behavior" in check["detail"]
    assert report["rankings_allowed"] is False
    assert report["status"] == "limited"


def test_collect_filter_errors_lists_unsupported_filters_without_running(workspace: Workspace, bundle) -> None:
    workiq = create_provider(default_provider_config("workiq-retrieval"), workspace=workspace, bundle=bundle)
    errors = collect_filter_errors([workiq], bundle)
    assert "workiq-retrieval" in errors
    assert errors["workiq-retrieval"]
    assert "UNSUPPORTED_FILTERS" in errors["workiq-retrieval"][0]
    assert "query " in errors["workiq-retrieval"][0]


def test_comparability_report_shape_is_json_serializable(config_factory, workspace, bundle) -> None:
    import json

    config = config_factory(keys=("local-bm25",), k=5)
    provider = create_provider(config.providers[0], workspace=workspace, bundle=bundle)
    report = _evaluate(config, bundle, [provider.capabilities])
    serialized = json.dumps(report)
    assert '"rankings_allowed": true' in serialized
    assert '"checks"' in serialized
    assert "Duplicate and unmapped hits occupy zero-gain rank slots" in report["limit_interpretation"]
    assert "undefined for unranked responses" in report["limit_interpretation"]


def _tiny_bundle(
    *,
    documents: list[Document] | None = None,
    queries: list[Query] | None = None,
    judgments: list[RelevanceJudgment] | None = None,
) -> DatasetBundle:
    docs = documents or [Document(id="d0", text="travel expense reimbursement policy")]
    qs = queries or [Query(id="q0", text="travel expense reimbursement")]
    js = judgments or [RelevanceJudgment(query_id=qs[0].id, document_id=docs[0].id, grade=1)]
    return DatasetBundle(
        manifest=DatasetManifest(id="tiny", version="1.0.0", name="Tiny"),
        documents=docs,
        queries=qs,
        judgments=js,
    )


def test_document_acls_without_query_context_block_remote_trimming(workspace: Workspace) -> None:
    bundle = _tiny_bundle(
        documents=[
            Document(id="secret", text="restricted executive policy", allowed_principals=["bob"]),
            Document(id="public", text="public policy"),
        ],
        queries=[Query(id="q0", text="restricted executive policy")],
        judgments=[RelevanceJudgment(query_id="q0", document_id="secret", grade=1)],
    )
    validation = validate_bundle(bundle)
    assert validation.valid is True
    assert any(issue.code == "ACL_QUERY_WITHOUT_CONTEXT" for issue in validation.issues)
    sha = content_sha256(bundle)
    local = default_provider_config("local-bm25")
    remote = default_provider_config("copilot-retrieval").model_copy(
        update={
            "execution_mode": "live",
            "indexing_status": "complete",
            "corpus_binding": sha,
            "index_freshness": "2026-12-18 snapshot",
        }
    )
    config = RunConfig(
        name="ACL without query context",
        dataset_id="tiny",
        dataset_version="1.0.0",
        dataset_sha256=sha,
        providers=[local, remote],
        k=2,
    )
    caps = [create_provider(p, workspace=workspace, bundle=bundle).capabilities for p in config.providers]
    report = _evaluate(config, bundle, caps)
    check = _checks(report)["access_context"]
    assert check["passed"] is False
    assert "Document ACLs" in check["detail"]
    assert report["rankings_allowed"] is False


def test_equal_remote_freshness_values_are_comparable_and_differences_block(
    workspace: Workspace,
) -> None:
    bundle = _tiny_bundle()
    sha = content_sha256(bundle)
    left = default_provider_config("copilot-retrieval").model_copy(
        update={
            "execution_mode": "live",
            "indexing_status": "complete",
            "corpus_binding": sha,
            "index_freshness": "2026-12-18 snapshot",
        }
    )
    right = default_provider_config("graph-search").model_copy(
        update={
            "execution_mode": "live",
            "indexing_status": "complete",
            "corpus_binding": sha,
            "index_freshness": "2026-12-18 snapshot",
        }
    )
    config = RunConfig(
        name="Equal freshness",
        dataset_id="tiny",
        dataset_version="1.0.0",
        dataset_sha256=sha,
        providers=[left, right],
        k=2,
    )
    caps = [create_provider(p, workspace=workspace, bundle=bundle).capabilities for p in config.providers]
    equal = _evaluate(config, bundle, caps)
    assert _checks(equal)["index_freshness"]["passed"] is True
    assert equal["status"] == "limited"
    assert equal["rankings_allowed"] is False
    ranking_check = _checks(equal)["ranking_semantics"]
    assert ranking_check["passed"] is False
    assert ranking_check["impact"] == "blocks_ranking"
    assert "score_desc_derived" in ranking_check["detail"]
    assert "provider_order" in ranking_check["detail"]

    differing_config = config.model_copy(
        update={"providers": [left, right.model_copy(update={"index_freshness": "2026-12-19 snapshot"})]}
    )
    differing = _evaluate(differing_config, bundle, caps)
    check = _checks(differing)["index_freshness"]
    assert check["passed"] is False
    assert "Declared values are missing or differ" in check["detail"]
    assert differing["rankings_allowed"] is False


def test_index_snapshot_declarations_are_validated_and_compared(workspace: Workspace) -> None:
    with pytest.raises(ValidationError, match="supplied together"):
        ProviderConfig(id="x", provider="copilot-retrieval", name="X", index_snapshot_id="idx-1")
    with pytest.raises(ValidationError, match="supplied together"):
        ProviderConfig(
            id="x", provider="copilot-retrieval", name="X", index_snapshot_sha256="a" * 64
        )
    with pytest.raises(ValidationError, match="must not be blank"):
        ProviderConfig(
            id="x", provider="copilot-retrieval", name="X",
            index_snapshot_id="   ", index_snapshot_sha256="a" * 64,
        )

    bundle = _tiny_bundle()
    sha = content_sha256(bundle)
    left = default_provider_config("copilot-retrieval").model_copy(
        update={
            "execution_mode": "live",
            "indexing_status": "complete",
            "corpus_binding": sha,
            "index_freshness": "2026-12-18 snapshot",
            "index_snapshot_id": "idx-2026-12-18",
            "index_snapshot_sha256": "a" * 64,
        }
    )
    right = default_provider_config("graph-search").model_copy(
        update={
            "execution_mode": "live",
            "indexing_status": "complete",
            "corpus_binding": sha,
            "index_freshness": "2026-12-18 snapshot",
            "index_snapshot_id": "idx-2026-12-18",
            "index_snapshot_sha256": "a" * 64,
        }
    )
    config = RunConfig(
        name="Snapshot comparison",
        dataset_id="tiny",
        dataset_version="1.0.0",
        dataset_sha256=sha,
        providers=[left, right],
        k=2,
    )
    caps = [create_provider(p, workspace=workspace, bundle=bundle).capabilities for p in config.providers]
    matching = _evaluate(config, bundle, caps)
    check = _checks(matching)["index_snapshot"]
    assert check["passed"] is True
    assert "self-attested, not cryptographically verified" in check["detail"]
    assert "idx-2026-12-18" in check["detail"]

    different = config.model_copy(
        update={"providers": [left, right.model_copy(update={"index_snapshot_sha256": "b" * 64})]}
    )
    mismatch = _checks(_evaluate(different, bundle, caps))["index_snapshot"]
    assert mismatch["passed"] is False
    assert "missing, partial or differ" in mismatch["detail"]

    missing = config.model_copy(
        update={"providers": [left, right.model_copy(update={"index_snapshot_id": None, "index_snapshot_sha256": None})]}
    )
    absent = _checks(_evaluate(missing, bundle, caps))["index_snapshot"]
    assert absent["passed"] is False
    assert "unspecified" in absent["detail"]

    undeclared = config.model_copy(
        update={
            "providers": [
                left.model_copy(update={"index_snapshot_id": None, "index_snapshot_sha256": None}),
                right.model_copy(update={"index_snapshot_id": None, "index_snapshot_sha256": None}),
            ]
        }
    )
    informational = _checks(_evaluate(undeclared, bundle, caps))["index_snapshot"]
    assert informational["passed"] is True
    assert "self-attested" in informational["detail"]


def test_local_only_corpus_acl_without_query_context_blocks_access_gate(
    workspace: Workspace, config_factory
) -> None:
    bundle = _tiny_bundle(
        documents=[
            Document(id="secret", text="restricted policy", allowed_principals=["bob"]),
            Document(id="public", text="public policy"),
        ],
        queries=[Query(id="q0", text="restricted policy")],
        judgments=[RelevanceJudgment(query_id="q0", document_id="secret", grade=1)],
    )
    bundle = bundle.model_copy(
        update={
            "manifest": bundle.manifest.model_copy(
                update={"id": "acl-local", "content_sha256": content_sha256(bundle)}
            )
        }
    )
    config = config_factory(keys=("local-bm25",), k=2)
    config = config.model_copy(
        update={
            "dataset_id": bundle.manifest.id,
            "dataset_sha256": content_sha256(bundle),
            "query_ids": ["q0"],
        }
    )
    caps = [create_provider(config.providers[0], workspace=workspace, bundle=bundle).capabilities]
    report = _evaluate(config, bundle, caps)
    check = _checks(report)["access_context"]
    assert check["passed"] is False
    assert "no access_context" in check["detail"]
    assert report["rankings_allowed"] is False
    assert report["status"] == "limited"


def test_preflight_filter_and_access_checks_use_only_selected_queries(
    workspace: Workspace,
) -> None:
    from copilot_rag_benchmark.runner import preflight_config

    bundle = _tiny_bundle(
        queries=[
            Query(id="q_plain", text="travel expense"),
            Query(id="q_filtered", text="travel expense", filters={"department": "Finance"}),
            Query(
                id="q_scoped",
                text="travel expense",
                access_context=AccessContext(principal="alice"),
            ),
        ],
        judgments=[
            RelevanceJudgment(query_id="q_plain", document_id="d0", grade=1),
            RelevanceJudgment(query_id="q_filtered", document_id="d0", grade=1),
            RelevanceJudgment(query_id="q_scoped", document_id="d0", grade=1),
        ],
    )
    sha = content_sha256(bundle)
    workiq = default_provider_config("workiq-retrieval").model_copy(
        update={
            "execution_mode": "live",
            "indexing_status": "complete",
            "corpus_binding": sha,
            "index_freshness": "2026-12-18 snapshot",
        }
    )

    def run_preflight(query_ids: list[str]) -> dict[str, Any]:
        config = RunConfig(
            name="Selected queries",
            dataset_id="tiny",
            dataset_version="1.0.0",
            dataset_sha256=sha,
            providers=[workiq],
            query_ids=query_ids,
            k=2,
        )
        return preflight_config(config, workspace=workspace, bundle=bundle)

    plain = run_preflight(["q_plain"])
    assert plain["query_count"] == 1
    assert plain["can_run"] is True
    assert plain["filter_errors"] == {}
    assert _checks(plain["comparability"])["filter_support"]["passed"] is True
    assert _checks(plain["comparability"])["access_context"]["passed"] is True

    with_filtered = run_preflight(["q_plain", "q_filtered"])
    errors = with_filtered["filter_errors"]["workiq-retrieval"]
    assert with_filtered["can_run"] is False
    assert len(errors) == 1 and "q_filtered" in errors[0] and "q_plain" not in errors[0]
    assert _checks(with_filtered["comparability"])["filter_support"]["passed"] is False

    with_scoped = run_preflight(["q_plain", "q_scoped"])
    assert with_scoped["can_run"] is True
    assert with_scoped["filter_errors"] == {}
    access = _checks(with_scoped["comparability"])["access_context"]
    assert access["passed"] is False
    assert with_scoped["comparability"]["rankings_allowed"] is False


def test_observed_capability_contract_check_passes_and_reports_concrete_violations() -> None:
    from types import SimpleNamespace

    from copilot_rag_benchmark.analysis import _observed_capability_contract_check
    from copilot_rag_benchmark.models import RetrievalResponse, RetrievedHit
    from copilot_rag_benchmark.providers import default_provider_config

    config = default_provider_config("local-bm25")
    record = SimpleNamespace(config=SimpleNamespace(providers=[config]))
    good = RetrievalResponse(
        provider_id=config.id,
        query_id="q1",
        source_unit="document",
        ranking_policy="provider_order",
        hits=[RetrievedHit(rank=1, document_id="d1", score=0.5)],
    )
    passed = _observed_capability_contract_check(
        record, [{"provider_id": config.id, "status": "completed", "response": good}]
    )
    assert passed is not None and passed["passed"] is True
    assert "All observed responses respect" in passed["detail"]
    bad = RetrievalResponse(
        provider_id=config.id,
        query_id="q1",
        source_unit="passage",
        ranking_policy="score_desc_derived",
        hits=[RetrievedHit(rank=1, document_id="d1", score=0.5)],
    )
    failed = _observed_capability_contract_check(
        record, [{"provider_id": config.id, "status": "completed", "response": bad}]
    )
    assert failed is not None and failed["passed"] is False
    assert "source_unit='passage'" in failed["detail"]
    assert "ranking_policy='score_desc_derived'" in failed["detail"]
    assert _observed_capability_contract_check(record, None) is None

"""Fixture-backed Microsoft adapter contracts (no live tenant calls)."""

from __future__ import annotations

import json
from typing import Any

import pytest
from test_providers import make_query, tiny_bundle

from copilot_rag_benchmark.errors import (
    InvalidFilterError,
    ProviderAuthError,
    ProviderError,
    ProviderInputError,
    ProviderRateLimitError,
)
from copilot_rag_benchmark.models import Query
from copilot_rag_benchmark.providers import copilot_retrieval as copilot_module
from copilot_rag_benchmark.providers import create_provider
from copilot_rag_benchmark.providers import graph_search as graph_module
from copilot_rag_benchmark.providers import workiq as workiq_module
from copilot_rag_benchmark.providers.copilot_retrieval import (
    COPILOT_RETRIEVAL_ENDPOINT,
    normalize_copilot_response,
)
from copilot_rag_benchmark.providers.graph_search import (
    GRAPH_SEARCH_ENDPOINT,
    normalize_graph_response,
)
from copilot_rag_benchmark.providers.http import HttpResponse
from copilot_rag_benchmark.providers.registry import default_provider_config
from copilot_rag_benchmark.providers.resolver import DocumentResolver
from copilot_rag_benchmark.providers.workiq import (
    WORKIQ_PAYLOAD_KEY,
    normalize_workiq_tool_result,
)
from copilot_rag_benchmark.workspace import Workspace


class StubTransport:
    def __init__(self, *responses: HttpResponse | Exception) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def request(self, method: str, url: str, **kwargs: Any) -> HttpResponse:
        self.calls.append({"method": method, "url": url, **kwargs})
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def json_response(payload: dict[str, Any], status: int = 200) -> HttpResponse:
    return HttpResponse(status=status, body=json.dumps(payload).encode("utf-8"))


def configure_fixture(
    workspace: Workspace, key: str, name: str, responses: dict[str, Any], **extra: Any
) -> Any:
    (workspace.root / name).write_text(json.dumps(responses), encoding="utf-8")
    config = default_provider_config(key)
    settings = dict(config.settings)
    settings.update(extra)
    settings["fixture_path"] = name
    return config.model_copy(update={"execution_mode": "fixture", "settings": settings})


def copilot_raw(expense_url: str, travel_url: str) -> dict[str, Any]:
    return {
        "retrievalHits": [
            {
                "webUrl": travel_url,
                "resourceType": "sharePointFile",
                "resourceMetadata": {"title": "Travel policy", "author": "Alice"},
                "sensitivityLabel": {"displayName": "Confidential"},
                "extracts": [
                    {"text": "Best extract text", "relevanceScore": 0.8, "pageNumbers": [2]},
                    {"text": "Lower extract", "relevanceScore": 0.1},
                ],
            },
            {
                "webUrl": expense_url,
                "resourceType": "sharePointFile",
                "resourceMetadata": {"title": "Expense policy"},
                "extracts": [{"text": "<b>Expense policy</b> body", "relevanceScore": 0.6}],
            },
            {
                "webUrl": "https://contoso.sharepoint.com/sites/Policy/Unknown.docx",
                "resourceType": "sharePointFile",
                "resourceMetadata": {"title": "Unknown doc"},
                "extracts": [{"text": "Unknown extract", "relevanceScore": 0.7}],
            },
        ],
        "requestId": "request-fixture-1",
    }


def test_copilot_normalization_sorts_unordered_extracts_and_preserves_metadata() -> None:
    bundle = tiny_bundle()
    resolver = DocumentResolver(bundle.documents)
    raw = copilot_raw(bundle.documents[0].uri, bundle.documents[1].uri)
    hits = normalize_copilot_response(raw, provider_id="copilot", query_id="q", limit=10, resolver=resolver)
    assert [hit.document_id for hit in hits] == ["travel-policy", None, "expense-policy"]
    assert [hit.score for hit in hits] == [0.8, 0.7, 0.6]
    assert [hit.rank for hit in hits] == [1, 2, 3]
    top = hits[0]
    assert top.title == "Travel policy"
    assert top.score_kind == "copilot_relevance_score"
    assert top.text == "Best extract text"
    assert top.source_url == bundle.documents[1].uri
    assert top.native_ids["source_index"] == "0"
    assert top.metadata["sensitivity_label"] == {"displayName": "Confidential"}
    assert len(top.metadata["extracts"]) == 2
    assert top.metadata["extracts"][0]["pageNumbers"] == [2]
    # Markup is stripped from the third hit's extract, but not treated as HTML.
    assert hits[2].text == "Expense policy body"
    assert hits[1].metadata["resolution_method"] is None
    assert hits[1].document_id is None
    # limit applies after rank derivation.
    limited = normalize_copilot_response(raw, provider_id="copilot", query_id="q", limit=2, resolver=resolver)
    assert [hit.document_id for hit in limited] == ["travel-policy", None]
    assert len(normalize_copilot_response(raw, provider_id="c", query_id="q", limit=0, resolver=resolver)) == 0


@pytest.mark.parametrize(
    "raw",
    [
        {},
        {"retrievalHits": {"not": "a list"}},
        {"retrievalHits": ["not-an-object"]},
        {"retrievalHits": [{"extracts": "not-a-list"}]},
        {"retrievalHits": [{"extracts": ["not-an-object"]}]},
    ],
)
def test_copilot_malformed_shapes_fail_loudly(raw: dict[str, Any]) -> None:
    with pytest.raises(ProviderError) as exc:
        normalize_copilot_response(
            raw,
            provider_id="copilot",
            query_id="q",
            limit=5,
            resolver=DocumentResolver([]),
        )
    assert exc.value.code == "MALFORMED_PROVIDER_RESPONSE"


def test_copilot_missing_scores_preserve_order_and_become_unranked(workspace: Workspace) -> None:
    bundle = tiny_bundle()
    resolver = DocumentResolver(bundle.documents)
    raw = {
        "retrievalHits": [
            {
                "webUrl": bundle.documents[0].uri,
                "extracts": [{"text": "unscored first"}],
            },
            {
                "webUrl": bundle.documents[1].uri,
                "extracts": [{"text": "scored second", "relevanceScore": 0.9}],
            },
        ]
    }
    hits = normalize_copilot_response(raw, provider_id="copilot", query_id="q", limit=5, resolver=resolver)
    assert [hit.text for hit in hits] == ["unscored first", "scored second"]
    assert [hit.score_kind for hit in hits] == ["none", "copilot_relevance_score"]
    # Exercise the execute-level policy through a real fixture provider.
    config = configure_fixture(workspace, "copilot-retrieval", "missing-scores.json", {"q": raw})
    provider = create_provider(config, workspace=workspace, bundle=bundle)
    response = provider.query(Query(id="q", text="policy"), limit=5, timeout_seconds=2.0)
    assert response.ranking_policy == "unranked"
    assert response.diagnostics["scored_hits"] == 1
    assert response.diagnostics["missing_score_hits"] == 1
    assert "unranked" in response.score_semantics


def test_copilot_equal_scores_use_stable_tie_break_independent_of_response_order() -> None:
    bundle = tiny_bundle()
    resolver = DocumentResolver(bundle.documents[:2])
    hits = [
        {
            "webUrl": bundle.documents[0].uri,
            "extracts": [{"text": "first", "relevanceScore": 0.75}],
        },
        {
            "webUrl": bundle.documents[1].uri,
            "extracts": [{"text": "second", "relevanceScore": 0.75}],
        },
    ]
    first = normalize_copilot_response(
        {"retrievalHits": hits}, provider_id="copilot", query_id="q", limit=5, resolver=resolver
    )
    second = normalize_copilot_response(
        {"retrievalHits": list(reversed(hits))},
        provider_id="copilot",
        query_id="q",
        limit=5,
        resolver=resolver,
    )
    assert [hit.document_id for hit in first] == [hit.document_id for hit in second]
    assert [hit.score for hit in first] == [hit.score for hit in second] == [0.75, 0.75]


def test_copilot_external_item_filters_fail_closed(
    workspace: Workspace,
) -> None:
    bundle = tiny_bundle()
    config = default_provider_config("copilot-retrieval")
    settings = dict(config.settings)
    settings["data_source"] = "externalItem"
    provider = create_provider(config.model_copy(update={"settings": settings}), workspace=workspace, bundle=bundle)

    with pytest.raises(InvalidFilterError, match="externalItem"):
        provider.validate_filters({"title": "Policy"})
    with pytest.raises(InvalidFilterError, match="externalItem"):
        provider.query(Query(id="q", text="policy", filters={"title": "Policy"}), limit=5, timeout_seconds=2.0)


def test_copilot_fixture_execution_is_explicitly_not_live(workspace: Workspace) -> None:
    bundle = tiny_bundle()
    raw = copilot_raw(bundle.documents[0].uri, bundle.documents[1].uri)
    config = configure_fixture(workspace, "copilot-retrieval", "copilot-fixture.json", {"q": raw}, billing_mode="payg_preview")
    provider = create_provider(config, workspace=workspace, bundle=bundle)
    response = provider.query(make_query(), limit=25, timeout_seconds=2.0)
    assert [hit.document_id for hit in response.hits] == ["travel-policy", None, "expense-policy"]
    assert response.ranking_policy == "score_desc_derived"
    assert response.source_unit == "document"
    assert response.raw_response == raw
    assert response.request_id == "request-fixture-1"
    assert response.diagnostics["execution_mode"] == "fixture"
    assert response.diagnostics["request"]["dataSource"] == "sharePoint"
    assert response.diagnostics["request"]["maximumNumberOfResults"] == 25
    assert response.diagnostics["results_are_documented_unordered"] is True
    assert response.usage.api_calls is None
    assert response.cost.basis == "unknown" and response.cost.amount is None
    with pytest.raises(ProviderInputError) as exc:
        provider.query(make_query(), limit=26, timeout_seconds=2.0)
    assert exc.value.code == "RESULT_LIMIT_UNSUPPORTED"
    with pytest.raises(ProviderInputError) as exc:
        provider.query(make_query(text="x" * 1501), limit=25, timeout_seconds=2.0)
    assert exc.value.code == "QUERY_TOO_LONG"
    with pytest.raises(ProviderError) as exc:
        provider.query(Query(id="missing", text="Meal policy"), limit=5, timeout_seconds=2.0)
    assert exc.value.code == "FIXTURE_MISSING"


def test_copilot_live_request_shape_and_costs_use_injected_transport(
    workspace: Workspace, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = tiny_bundle()
    raw = copilot_raw(bundle.documents[0].uri, bundle.documents[1].uri)
    monkeypatch.setenv("COPILOT_RAG_GRAPH_TOKEN", "synthetic-test-token")
    transport = StubTransport(json_response(raw))
    config = default_provider_config("copilot-retrieval")
    provider = create_provider(config, workspace=workspace, bundle=bundle, transport=transport)
    response = provider.query(make_query(filters={"title": "Policy"}), limit=5, timeout_seconds=9.0)
    assert len(transport.calls) == 1
    call = transport.calls[0]
    assert call["method"] == "POST"
    assert call["url"] == COPILOT_RETRIEVAL_ENDPOINT
    assert call["timeout"] == 9.0
    assert call["headers"]["Authorization"] == "Bearer synthetic-test-token"
    assert call["json_body"]["queryString"] == "meal reimbursement policy"
    assert call["json_body"]["filterExpression"] == 'Title:"Policy"'
    assert call["json_body"]["maximumNumberOfResults"] == 5
    assert call["json_body"]["dataSource"] == "sharePoint"
    assert call["json_body"]["resourceMetadata"] == ["title", "author"]
    assert response.usage.api_calls == 1
    assert response.cost.basis == "unknown" and response.cost.amount is None
    assert response.diagnostics["execution_mode"] == "live"

    for mode, basis, amount in (
        ("payg_preview", "estimated", 0.10),
        ("copilot_license", "not_billed", 0.0),
    ):
        config = default_provider_config("copilot-retrieval")
        settings = dict(config.settings)
        settings["billing_mode"] = mode
        provider = create_provider(
            config.model_copy(update={"settings": settings}),
            workspace=workspace,
            bundle=bundle,
            transport=StubTransport(json_response(raw)),
        )
        response = provider.query(make_query(), limit=5, timeout_seconds=2.0)
        assert response.cost.basis == basis
        assert response.cost.amount == amount
        assert response.cost.pricing_source is not None
        assert response.usage.api_calls == 1


def test_copilot_live_missing_token_and_http_errors(
    workspace: Workspace, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = tiny_bundle()
    monkeypatch.delenv("COPILOT_RAG_GRAPH_TOKEN", raising=False)
    monkeypatch.setattr(copilot_module, "resolve_token", lambda *_args, **_kwargs: None)
    provider = create_provider(default_provider_config("copilot-retrieval"), workspace=workspace, bundle=bundle)
    with pytest.raises(ProviderAuthError) as exc:
        provider.query(make_query(), limit=5, timeout_seconds=2.0)
    assert "COPILOT_RAG_GRAPH_TOKEN" in exc.value.message

    monkeypatch.setattr(
        copilot_module, "resolve_token", lambda *_args, **_kwargs: "synthetic-test-token"
    )
    transport = StubTransport(
        HttpResponse(
            status=429,
            headers={"retry-after": "7"},
            body=json.dumps({"error": {"message": "Too many requests"}}).encode(),
        )
    )
    provider = create_provider(
        default_provider_config("copilot-retrieval"),
        workspace=workspace,
        bundle=bundle,
        transport=transport,
    )
    with pytest.raises(ProviderRateLimitError) as exc:
        provider.query(make_query(), limit=5, timeout_seconds=2.0)
    assert exc.value.retry_after_seconds == 7.0
    assert exc.value.retryable is True
    assert len(transport.calls) == 1  # runner, not adapter, owns retries
    assert "synthetic-test-token" not in str(exc.value)


def test_copilot_configuration_validation() -> None:
    with pytest.raises(ProviderInputError) as exc:
        provider_config = default_provider_config("copilot-retrieval")
        settings = dict(provider_config.settings)
        settings["data_source"] = "not-a-source"
        from copilot_rag_benchmark.providers.registry import _capabilities

        caps = _capabilities("copilot-retrieval", provider_id="copilot-retrieval", execution_mode="live")
        from copilot_rag_benchmark.providers.copilot_retrieval import CopilotRetrievalProvider

        CopilotRetrievalProvider(provider_config.model_copy(update={"settings": settings}), caps)
    assert exc.value.code == "INVALID_DATA_SOURCE"


def graph_raw(travel_url: str) -> dict[str, Any]:
    return {
        "value": [
            {
                "hitsContainers": [
                    {
                        "total": 2,
                        "moreResultsAvailable": True,
                        "hits": [
                            {
                                "hitId": "hit-1",
                                "rank": 1,
                                "summary": "<b>Travel</b> policy summary",
                                "resource": {
                                    "@odata.type": "#microsoft.graph.driveItem",
                                    "id": "drive-travel",
                                    "name": "Travel.md",
                                    "webUrl": travel_url,
                                    "fields": {"title": "Travel policy", "author": "Bob"},
                                },
                            },
                            {
                                "hitId": "hit-2",
                                "rank": 3,
                                "summary": "Second hit",
                                "resource": {
                                    "id": "unmapped-id",
                                    "name": "Unmapped.docx",
                                    "webUrl": "https://contoso.sharepoint.com/sites/Policy/Unmapped.docx",
                                },
                            },
                        ],
                    }
                ]
            }
        ]
    }


def test_graph_normalization_preserves_provider_order_without_numeric_score() -> None:
    bundle = tiny_bundle()
    resolver = DocumentResolver(bundle.documents)
    raw = graph_raw(bundle.documents[1].uri)
    hits = normalize_graph_response(raw, provider_id="graph", query_id="q", limit=10, resolver=resolver)
    assert [hit.document_id for hit in hits] == ["travel-policy", None]
    assert [hit.rank for hit in hits] == [1, 2]
    assert hits[0].title == "Travel policy"
    assert hits[0].text == "Travel policy summary"
    assert hits[0].score is None
    assert hits[0].score_kind == "ordinal_rank_only"
    assert hits[0].source_url == bundle.documents[1].uri
    assert hits[0].native_ids == {"hitId": "hit-1", "resourceId": "drive-travel", "webUrl": bundle.documents[1].uri}
    assert hits[0].metadata["provider_rank"] == 1
    assert hits[1].metadata["provider_rank"] == 3
    assert hits[1].score is None
    assert len(normalize_graph_response(raw, provider_id="graph", query_id="q", limit=1, resolver=resolver)) == 1
    for bad in ({}, {"value": {}}, {"value": ["bad"]}, {"value": [{"hitsContainers": {}}]}, {"value": [{"hitsContainers": [{"hits": {}}]}]}):
        with pytest.raises(ProviderError) as exc:
            normalize_graph_response(bad, provider_id="graph", query_id="q", limit=5, resolver=resolver)
        assert exc.value.code == "MALFORMED_PROVIDER_RESPONSE"


def test_graph_fixture_request_builds_kql_and_marks_fixture_usage_unknown(workspace: Workspace) -> None:
    bundle = tiny_bundle()
    raw = graph_raw(bundle.documents[1].uri)
    config = configure_fixture(workspace, "graph-search", "graph-fixture.json", {"q": raw})
    provider = create_provider(config, workspace=workspace, bundle=bundle)
    response = provider.query(make_query(filters={"path": "/sites/Policy"}), limit=10, timeout_seconds=2.0)
    assert [hit.document_id for hit in response.hits] == ["travel-policy", None]
    assert response.ranking_policy == "provider_order"
    assert response.source_unit == "document"
    assert response.raw_response == raw
    assert response.usage.api_calls is None
    assert response.cost.basis == "unknown"
    assert response.diagnostics["execution_mode"] == "fixture"
    assert response.diagnostics["requested_size"] == 25
    assert response.diagnostics["entity_types"] == ["driveItem"]
    assert response.diagnostics["total_reported"] == 2
    assert response.diagnostics["more_results_available"] is True
    assert response.diagnostics["query_had_canonical_filters"] is True
    assert response.diagnostics["provider_order_preserved"] is True
    with pytest.raises(InvalidFilterError):
        provider.validate_request(make_query(filters={"site_id": "contoso"}), 10)
    with pytest.raises(ProviderError) as exc:
        provider.query(Query(id="missing", text="meal policy"), limit=5, timeout_seconds=2.0)
    assert exc.value.code == "FIXTURE_MISSING"


def test_graph_live_request_uses_delegated_token_and_ordered_query(
    workspace: Workspace, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = tiny_bundle()
    raw = graph_raw(bundle.documents[1].uri)
    monkeypatch.setenv("COPILOT_RAG_GRAPH_TOKEN", "synthetic-test-token")
    transport = StubTransport(json_response(raw))
    config = default_provider_config("graph-search")
    settings = dict(config.settings)
    settings.update({"entity_types": ["driveItem"], "page_size": 3, "fields": ["title", "author"]})
    provider = create_provider(config.model_copy(update={"settings": settings}), workspace=workspace, bundle=bundle, transport=transport)
    query = make_query(text="travel policy", filters={"author": "Bob"})
    response = provider.query(query, limit=10, timeout_seconds=3.5)
    assert len(transport.calls) == 1
    call = transport.calls[0]
    assert call["method"] == "POST"
    assert call["url"] == GRAPH_SEARCH_ENDPOINT
    assert call["headers"]["Authorization"] == "Bearer synthetic-test-token"
    request = call["json_body"]["requests"][0]
    assert request["entityTypes"] == ["driveItem"]
    assert request["size"] == 10  # max(limit=10, configured page_size=3)
    assert request["from"] == 0
    assert request["fields"] == ["title", "author"]
    assert request["query"]["queryString"] == '(travel policy) AND (Author:"Bob")'
    assert response.usage.api_calls == 1
    assert response.cost.basis == "unknown" and response.cost.amount is None
    assert response.diagnostics["execution_mode"] == "live"

    monkeypatch.setattr(graph_module, "resolve_token", lambda *_args, **_kwargs: None)
    provider = create_provider(default_provider_config("graph-search"), workspace=workspace, bundle=bundle)
    with pytest.raises(ProviderError) as exc:
        provider.query(make_query(), limit=5, timeout_seconds=2.0)
    assert exc.value.code == "PROVIDER_AUTH_REQUIRED"
    assert "COPILOT_RAG_GRAPH_TOKEN" in exc.value.message


def test_graph_configuration_validation(workspace: Workspace) -> None:
    config = default_provider_config("graph-search")
    for key, value in (("entity_types", ["site"]), ("page_size", 0), ("page_size", 1001), ("fields", "title")):
        settings = dict(config.settings)
        settings[key] = value
        with pytest.raises(ProviderInputError):
            create_provider(config.model_copy(update={"settings": settings}), workspace=workspace, bundle=tiny_bundle())


def workiq_tool_result(expense_url: str) -> dict[str, Any]:
    return {
        "isError": False,
        "structuredContent": {
            WORKIQ_PAYLOAD_KEY: {
                "stoppedReason": "completed",
                "resultCount": 2,
                "conversationId": "conv-1",
                "results": [
                    {
                        "id": "result-1",
                        "webUrl": expense_url,
                        "markdown": "Grounded **passage** one",
                        "relevanceScore": 0.7,
                        "entityType": "DriveItem",
                        "contentProtection": {"status": "allowed"},
                        "sensitivityLabel": {"displayName": "Internal"},
                        "resourceMetadata": {"title": "Expense policy"},
                    },
                    {
                        "id": "result-2",
                        "webUrl": "https://contoso.sharepoint.com/sites/Policy/Unmapped.docx",
                        "markdown": "Unmapped passage",
                        "resourceMetadata": {"name": "Unmapped"},
                        "contentProtection": {"status": "allowed"},
                    },
                ],
            }
        },
    }


def test_workiq_normalization_reads_structured_content_and_preserves_passage_identity() -> None:
    bundle = tiny_bundle()
    resolver = DocumentResolver(bundle.documents)
    tool_result = workiq_tool_result(bundle.documents[0].uri)
    hits, diagnostics = normalize_workiq_tool_result(
        tool_result, provider_id="workiq", query_id="q", limit=5, resolver=resolver
    )
    assert [hit.document_id for hit in hits] == ["expense-policy", None]
    assert [hit.passage_id for hit in hits] == ["q:result-1", "q:result-2"]
    assert hits[0].text == "Grounded **passage** one"
    assert hits[0].title == "Expense policy"
    assert hits[0].score == 0.7
    assert hits[0].score_kind == "workiq_relevance_score"
    assert hits[0].metadata["content_protection"] == {"status": "allowed"}
    assert hits[0].metadata["sensitivity_label"] == {"displayName": "Internal"}
    assert hits[0].metadata["entity_type"] == "DriveItem"
    assert hits[1].title == "Unmapped"
    assert diagnostics["result_count_reported"] == 2
    assert diagnostics["stopped_reason"] == "completed"
    assert diagnostics["results_are_grounding_passages"] is True
    assert diagnostics["conversation_id"] == "conv-1"
    assert len(normalize_workiq_tool_result(tool_result, provider_id="workiq", query_id="q", limit=1, resolver=resolver)[0]) == 1


def test_workiq_withholds_non_allow_content_protection_before_model_context() -> None:
    bundle = tiny_bundle()
    resolver = DocumentResolver(bundle.documents)
    payload = workiq_tool_result(bundle.documents[0].uri)
    results = payload["structuredContent"][WORKIQ_PAYLOAD_KEY]["results"]
    results.extend(
        [
            {"id": "missing", "markdown": "WITHHELD-MISSING"},
            {"id": "blocked", "markdown": "WITHHELD-BLOCKED", "contentProtection": {"status": "blocked"}},
            {"id": "unknown", "markdown": "WITHHELD-UNKNOWN", "contentProtection": {"status": "needs-review"}},
        ]
    )
    hits, diagnostics = normalize_workiq_tool_result(
        payload, provider_id="workiq", query_id="q", limit=10, resolver=resolver
    )
    assert [hit.passage_id for hit in hits] == ["q:result-1", "q:result-2"]
    assert [hit.rank for hit in hits] == [1, 2]
    assert diagnostics["withheld_content_protection_count"] == 3
    assert diagnostics["withheld_content_protection_statuses"] == ["missing", "blocked", "needs-review"]
    assert all("WITHHELD" not in hit.text for hit in hits)

    limited, limited_diag = normalize_workiq_tool_result(
        payload, provider_id="workiq", query_id="q", limit=3, resolver=resolver
    )
    assert [hit.passage_id for hit in limited] == ["q:result-1", "q:result-2"]
    assert limited_diag["withheld_content_protection_count"] == 3

    # Withholding is a policy filter before the client-side K cap: a blocked
    # first result must not consume the only allowed slot.
    blocked_first = workiq_tool_result(bundle.documents[0].uri)
    first, second = blocked_first["structuredContent"][WORKIQ_PAYLOAD_KEY]["results"]
    first["contentProtection"] = {"status": "blocked"}
    only_allowed, diag = normalize_workiq_tool_result(
        blocked_first, provider_id="workiq", query_id="q", limit=1, resolver=resolver
    )
    assert [hit.passage_id for hit in only_allowed] == ["q:result-2"]
    assert diag["withheld_content_protection_count"] == 1
    assert only_allowed[0].title == "Unmapped"
    assert second["id"] == "result-2"


def test_workiq_malformed_and_stopped_results_are_not_retried() -> None:
    resolver = DocumentResolver([])
    with pytest.raises(ProviderError) as exc:
        normalize_workiq_tool_result({"content": []}, provider_id="w", query_id="q", limit=5, resolver=resolver)
    assert "structuredContent" in exc.value.message
    assert exc.value.code == "MALFORMED_PROVIDER_RESPONSE"
    no_payload = {"structuredContent": {"other": {}}}
    with pytest.raises(ProviderError) as exc:
        normalize_workiq_tool_result(no_payload, provider_id="w", query_id="q", limit=5, resolver=resolver)
    assert WORKIQ_PAYLOAD_KEY in exc.value.message
    stopped = {
        "structuredContent": {
            WORKIQ_PAYLOAD_KEY: {
                "stoppedReason": "consent_required",
                "errorCode": "AdminConsentRequired",
                "error": {"message": "The admin must consent."},
                "retryAfterSeconds": 3,
            }
        }
    }
    with pytest.raises(ProviderError) as exc:
        normalize_workiq_tool_result(stopped, provider_id="w", query_id="q", limit=5, resolver=resolver)
    assert exc.value.code == "WORKIQ_RETRIEVAL_NOT_COMPLETED"
    assert exc.value.retryable is False
    assert "AdminConsentRequired" in exc.value.message
    assert "retryAfterSeconds=3" in exc.value.message
    with pytest.raises(ProviderError) as exc:
        normalize_workiq_tool_result({"isError": True}, provider_id="w", query_id="q", limit=5, resolver=resolver)
    assert exc.value.code == "WORKIQ_TOOL_ERROR"
    missing_results = {"structuredContent": {WORKIQ_PAYLOAD_KEY: {"stoppedReason": "completed"}}}
    with pytest.raises(ProviderError) as exc:
        normalize_workiq_tool_result(missing_results, provider_id="w", query_id="q", limit=5, resolver=resolver)
    assert exc.value.code == "MALFORMED_PROVIDER_RESPONSE"


def test_workiq_fixture_execution_is_server_side_limited_and_not_billed(workspace: Workspace) -> None:
    bundle = tiny_bundle()
    tool_result = workiq_tool_result(bundle.documents[0].uri)
    config = configure_fixture(workspace, "workiq-retrieval", "workiq-fixture.json", {"q": tool_result})
    provider = create_provider(config, workspace=workspace, bundle=bundle)
    response = provider.query(make_query(), limit=1, timeout_seconds=2.0)
    assert len(response.hits) == 1
    assert response.hits[0].document_id == "expense-policy"
    assert response.source_unit == "passage"
    assert response.ranking_policy == "unranked"
    assert "not compared numerically" in response.score_semantics
    assert response.raw_response == tool_result
    assert response.usage.api_calls is None
    assert response.cost.basis == "unknown" and response.cost.amount is None
    assert response.diagnostics["execution_mode"] == "fixture"
    assert response.diagnostics["limit_applied_client_side"] is True
    assert response.diagnostics["request"]["strategy"] == "grounding"
    assert response.diagnostics["request"]["agent_id"] is None
    with pytest.raises(ProviderError) as exc:
        provider.query(Query(id="missing", text="expense"), limit=2, timeout_seconds=2.0)
    assert exc.value.code == "FIXTURE_MISSING"


def test_workiq_capability_configuration_is_validated(workspace: Workspace) -> None:
    config = default_provider_config("workiq-retrieval")

    def make(settings: dict[str, Any]) -> Any:
        return create_provider(config.model_copy(update={"settings": settings}), workspace=workspace, bundle=tiny_bundle())

    with pytest.raises(ProviderInputError, match="dataverse|Dataverse"):
        make({"capabilities": [{"name": "Dataverse"}]})
    with pytest.raises(ProviderInputError, match="GraphConnectors requires strategy='copilot'"):
        make(
            {
                "strategy": "grounding",
                "capabilities": [{"name": "GraphConnectors", "connections": [{"connection_id": "connection-1"}]}],
            }
        )
    with pytest.raises(ProviderInputError, match="nondefault agentId"):
        make({"agent_id": "agent-1", "capabilities": [{"name": "Email"}]})
    with pytest.raises(ProviderInputError, match="HTTPS"):
        make({"capabilities": [{"name": "OneDriveAndSharePoint", "items_by_url": [{"url": "http://example.invalid"}]}]})
    with pytest.raises(ProviderInputError, match="Unsupported field"):
        make({"capabilities": [{"name": "Email", "bogus": True}]})
    with pytest.raises(ProviderInputError, match="GraphConnectors requires"):
        make({"strategy": "grounding", "capabilities": [{"name": "GraphConnectors", "connections": []}]})
    with pytest.raises(ProviderInputError, match="must be 'grounding' or 'copilot'"):
        make({"strategy": "fast"})
    valid = make(
        {
            "strategy": "copilot",
            "capabilities": [
                {"name": "Email", "shared_mailbox": "shared@contoso.com"},
                {"name": "GraphConnectors", "connections": [{"connection_id": "connection-1", "additional_search_terms": "policy"}]},
            ],
        }
    )
    arguments = valid._arguments(make_query())
    assert arguments["strategy"] == "copilot"
    assert arguments["capabilities"][0] == {"name": "Email", "shared_mailbox": "shared@contoso.com"}
    assert arguments["capabilities"][1]["connections"][0]["connection_id"] == "connection-1"


def test_workiq_live_schema_rejects_drift_and_digest_is_canonical() -> None:
    schema = {
        "type": "object",
        "properties": {
            "query": {"type": "string"},
            "strategy": {"type": "string"},
            "capabilities": {"type": ["array", "null"]},
        },
        "required": ["query", "strategy"],
    }
    validated = {"query": "policy", "strategy": "grounding", "capabilities": None}
    digest = workiq_module.validate_workiq_retrieve_schema(schema, validated)
    assert len(digest) == 64
    reordered = dict(reversed(list(schema.items())))
    assert workiq_module.validate_workiq_retrieve_schema(reordered, validated) == digest
    with pytest.raises(ProviderError, match="malformed retrieve inputSchema"):
        workiq_module.validate_workiq_retrieve_schema(None, validated)
    with pytest.raises(ProviderError, match="no usable properties"):
        workiq_module.validate_workiq_retrieve_schema({"type": "object", "properties": {}}, validated)
    with pytest.raises(ProviderInputError, match="does not expose configured argument"):
        workiq_module.validate_workiq_retrieve_schema(schema, {**validated, "unknown": "x"})
    with pytest.raises(ProviderInputError, match="requires argument.*new_field"):
        workiq_module.validate_workiq_retrieve_schema({**schema, "required": ["query", "new_field"]}, validated)
    with pytest.raises(ProviderInputError, match="does not match the live schema type"):
        workiq_module.validate_workiq_retrieve_schema(
            {**schema, "properties": {**schema["properties"], "query": {"type": "integer"}}}, validated
        )
    with pytest.raises(ProviderError, match="unsupported type"):
        workiq_module.validate_workiq_retrieve_schema(
            {**schema, "properties": {**schema["properties"], "query": {"type": "chrono"}}}, validated
        )


def test_workiq_live_mcp_session_blocks_drift_and_returns_schema_digest(
    workspace: Workspace, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys
    import types

    schema_state = {
        "schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}, "strategy": {"type": "string"}},
            "required": ["query", "strategy", "unadvertised_required"],
        }
    }
    calls: list[tuple[str, dict[str, Any]]] = []

    class FakeTool:
        name = "retrieve"

        def model_dump(self, **_kwargs: Any) -> dict[str, Any]:
            return {"inputSchema": schema_state["schema"]}

    class FakeSession:
        def __init__(self, _read: Any, _write: Any) -> None:
            pass

        async def __aenter__(self) -> FakeSession:
            return self

        async def __aexit__(self, *_args: Any) -> bool:
            return False

        async def initialize(self) -> None:
            return None

        async def list_tools(self) -> Any:
            return types.SimpleNamespace(tools=[FakeTool()])

        async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
            calls.append((name, arguments))
            return {"ok": True}

    class FakeStreamContext:
        async def __aenter__(self) -> tuple[Any, Any, Any]:
            return None, None, None

        async def __aexit__(self, *_args: Any) -> bool:
            return False

    mcp = types.ModuleType("mcp")
    mcp.__path__ = []  # type: ignore[attr-defined]
    mcp.ClientSession = FakeSession  # type: ignore[attr-defined]
    client = types.ModuleType("mcp.client")
    client.__path__ = []  # type: ignore[attr-defined]
    stream = types.ModuleType("mcp.client.streamable_http")
    stream.streamablehttp_client = lambda *_args, **_kwargs: FakeStreamContext()  # type: ignore[attr-defined]
    for name, module in (
        ("mcp", mcp),
        ("mcp.client", client),
        ("mcp.client.streamable_http", stream),
    ):
        monkeypatch.setitem(sys.modules, name, module)

    monkeypatch.setattr(workiq_module, "resolve_token", lambda *_args, **_kwargs: "fake-token")
    provider = create_provider(default_provider_config("workiq-retrieval"), workspace=workspace, bundle=tiny_bundle())
    arguments = provider._arguments(make_query())
    with pytest.raises(ProviderInputError, match="requires argument.*unadvertised_required"):
        provider._call_live(arguments, timeout_seconds=1.0)
    assert calls == []

    schema_state["schema"] = {
        "type": "object",
        "properties": {"query": {"type": "string"}, "strategy": {"type": "string"}},
        "required": ["query", "strategy"],
    }
    payload, diagnostics = provider._call_live(arguments, timeout_seconds=1.0)
    assert payload == {"ok": True}
    assert calls == [("retrieve", arguments)]
    assert len(diagnostics["live_schema_sha256"]) == 64


def test_workiq_live_schema_digest_reaches_response_diagnostics(
    workspace: Workspace, monkeypatch: pytest.MonkeyPatch
) -> None:
    bundle = tiny_bundle()
    config = default_provider_config("workiq-retrieval")
    provider = create_provider(config, workspace=workspace, bundle=bundle)
    raw = workiq_tool_result(bundle.documents[0].uri)
    monkeypatch.setattr(
        workiq_module.WorkIQRetrievalProvider,
        "_call_live",
        lambda self, arguments, *, timeout_seconds: (raw, {"live_schema_sha256": "a" * 64}),
    )
    response = provider.query(make_query(), limit=5, timeout_seconds=2.0)
    assert response.diagnostics["live_schema_sha256"] == "a" * 64
    assert response.raw_response == raw
    assert response.diagnostics["execution_mode"] == "live"


def test_workiq_live_missing_token_is_auth_error(workspace: Workspace, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("COPILOT_RAG_WORKIQ_TOKEN", raising=False)
    monkeypatch.setattr(workiq_module, "resolve_token", lambda *_args, **_kwargs: None)
    config = default_provider_config("workiq-retrieval")
    provider = create_provider(config, workspace=workspace, bundle=tiny_bundle())
    with pytest.raises(ProviderAuthError) as exc:
        provider.query(make_query(), limit=5, timeout_seconds=2.0)
    assert "COPILOT_RAG_WORKIQ_TOKEN" in exc.value.message
    assert "admin consent" in exc.value.message

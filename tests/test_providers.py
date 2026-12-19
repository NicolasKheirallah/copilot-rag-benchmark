"""Registry, resolver, local reference retrievers, and safe Microsoft error mapping."""

from __future__ import annotations

from typing import Any

import pytest

from copilot_rag_benchmark.errors import (
    ConfigError,
    InvalidFilterError,
    ProviderAuthError,
    ProviderError,
    ProviderInputError,
    ProviderRateLimitError,
    UnsupportedCapabilityError,
)
from copilot_rag_benchmark.models import (
    AccessContext,
    DatasetBundle,
    DatasetManifest,
    Document,
    ProviderConfig,
    Query,
)
from copilot_rag_benchmark.providers import create_provider, provider_definitions
from copilot_rag_benchmark.providers.http import HttpResponse
from copilot_rag_benchmark.providers.microsoft_common import clean_display_text, map_http_error
from copilot_rag_benchmark.providers.registry import default_provider_config
from copilot_rag_benchmark.providers.resolver import DocumentResolver, canonicalize_url
from copilot_rag_benchmark.workspace import Workspace


def tiny_bundle() -> DatasetBundle:
    expense_url = "https://contoso.sharepoint.com/sites/Policy/Shared%20Documents/Expense.md"
    travel_url = "https://contoso.sharepoint.com/sites/Policy/Shared%20Documents/Travel.md"
    exec_url = "https://contoso.sharepoint.com/sites/Policy/Shared%20Documents/ExecutiveMemo.md"
    return DatasetBundle(
        manifest=DatasetManifest(id="tiny", version="1.0.0", name="Tiny corpus"),
        documents=[
            Document(
                id="expense-policy",
                title="Expense policy",
                text="Expense meal reimbursement policy. Employees may claim up to fifty dollars per day. "
                "Finance approval is required for exceptions.",
                uri=expense_url,
                identifiers={"driveId": "drive-expense", "listItemId": "list-expense"},
                metadata={"department": "Finance", "tags": ["expense", "policy"], "year": 2024},
            ),
            Document(
                id="travel-policy",
                title="Travel policy",
                text="Travel policy: book economy class for flights under six hours. Meal reimbursement follows "
                "the expense policy. Submit receipts within thirty days.",
                uri=travel_url,
                identifiers={"driveId": "drive-travel"},
                metadata={"department": "Travel", "tags": ["travel", "policy"], "year": 2023},
            ),
            Document(
                id="executive-memo",
                title="Executive memo",
                text="Executive meal reimbursement policy is ninety dollars per day for executives. "
                "This restricted document is only for the executive group.",
                uri=exec_url,
                identifiers={"driveId": "drive-exec"},
                allowed_principals=["group:exec"],
                metadata={"department": "Finance", "tags": ["expense"], "year": 2025},
            ),
        ],
        queries=[],
        judgments=[],
    )


def make_query(
    query_id: str = "q",
    *,
    text: str = "meal reimbursement policy",
    filters: dict[str, Any] | None = None,
    access_context: AccessContext | None = None,
) -> Query:
    return Query(id=query_id, text=text, filters=filters or {}, access_context=access_context)


def test_provider_definitions_are_explicit_and_do_not_claim_live_verification() -> None:
    definitions = provider_definitions()
    assert len(definitions) == 14
    by_key = {item["key"]: item for item in definitions}
    assert set(by_key) == {
        "local-bm25",
        "local-vector",
        "local-hybrid",
        "local-hybrid-rerank",
        "copilot-retrieval",
            "graph-search",
            "workiq-retrieval",
            "azure-ai-search",
            "custom-rest",
            "opensearch-rest",
            "qdrant-rest",
            "weaviate-rest",
            "chroma-rest",
            "pgvector",
        }
    for key in ("local-bm25", "local-vector", "local-hybrid", "local-hybrid-rerank"):
        assert by_key[key]["family"] == "custom-rag"
        assert by_key[key]["runnable_now"] is True
        assert by_key[key]["execution_modes"] == ["local"]
        assert by_key[key]["capabilities"]["maturity"] == "reference"
    for key in ("copilot-retrieval", "graph-search", "workiq-retrieval"):
        assert by_key[key]["family"] == "microsoft-365"
        assert by_key[key]["runnable_now"] is False
        assert by_key[key]["live_verified"] is False
        assert "live" in by_key[key]["execution_modes"]
        assert "fixture" in by_key[key]["execution_modes"]
        assert by_key[key]["capabilities"]["live_verified"] is False
        assert by_key[key]["credential_env"].startswith("COPILOT_RAG_")
        assert isinstance(by_key[key]["credential_present"], bool)
    assert by_key["copilot-retrieval"]["capabilities"]["max_top_k"] == 25
    assert by_key["workiq-retrieval"]["capabilities"]["result_unit"] == "passage"
    assert by_key["copilot-retrieval"]["capabilities"]["ranking_policy"] == "score_desc_derived"
    assert by_key["graph-search"]["capabilities"]["relevance_scores"] is False
    assert by_key["local-hybrid-rerank"]["default_settings"]["rerank_weight"] == 0.35
    for item in definitions:
        contract = item["capability_contract"]
        assert contract["schema"] == "provider-capability-contract-v1"
        assert contract["runtime_validation"] == "observed_capability_contract"
        assert contract["runtime_validated_fields"] == [
            "result_unit",
            "ranking_policy",
            "relevance_scores",
            "max_top_k",
        ]
    # No definition leaks token values; only the *name* of the expected env var.
    serialized = str(definitions)
    assert "Bearer " not in serialized
    assert by_key["copilot-retrieval"]["credential_env"] in serialized


def test_default_provider_configuration_and_unknown_provider_are_validated() -> None:
    local = default_provider_config("local-bm25")
    assert local.execution_mode == "local"
    assert local.indexing_status == "complete"
    copilot = default_provider_config("copilot-retrieval")
    assert copilot.execution_mode == "live"
    assert copilot.settings["token_env"] == "COPILOT_RAG_GRAPH_TOKEN"
    with pytest.raises(ConfigError, match="Unknown provider"):
        default_provider_config("does-not-exist")
    with pytest.raises(ConfigError):
        create_provider(
            ProviderConfig(id="x", provider="does-not-exist", name="X"),
            workspace=Workspace("/tmp/unused"),
            bundle=tiny_bundle(),
        )
    bad_mode = default_provider_config("copilot-retrieval").model_copy(update={"execution_mode": "local"})
    with pytest.raises(ConfigError, match="execution_mode"):
        create_provider(bad_mode, workspace=Workspace("/tmp/unused"), bundle=tiny_bundle())
    fixture_without_path = default_provider_config("copilot-retrieval").model_copy(
        update={"execution_mode": "fixture", "settings": {}}
    )
    with pytest.raises(ConfigError, match="fixture_path"):
        create_provider(fixture_without_path, workspace=Workspace("/tmp/unused"), bundle=tiny_bundle())


def test_canonicalize_url_and_resolver_are_conservative() -> None:
    assert canonicalize_url(
        "HTTPS://Contoso.SharePoint.com/sites/Policy/Expense.md/?utm_source=chat&id=42#section"
    ) == "https://contoso.sharepoint.com/sites/Policy/Expense.md/?id=42"
    assert canonicalize_url("mailto:someone@example.com") is None
    assert canonicalize_url("not a url") is None
    bundle = tiny_bundle()
    resolver = DocumentResolver(bundle.documents)
    expense_url = bundle.documents[0].uri
    assert resolver.resolve(candidates=[expense_url + "?utm_medium=email"]).document_id == "expense-policy"
    assert resolver.resolve(candidates=["drive-expense"]).document_id == "expense-policy"
    missing = resolver.resolve(candidates=["https://example.invalid/none"])
    assert missing is None
    # Ambiguous metadata identifiers never guess a mapping.
    documents = [
        Document(id="a", text="a", metadata={"webUrl": "https://contoso.sharepoint.com/same"}),
        Document(id="b", text="b", metadata={"webUrl": "https://contoso.sharepoint.com/same?utm_source=x"}),
    ]
    ambiguous = DocumentResolver(documents)
    assert ambiguous.resolve(candidates=["https://contoso.sharepoint.com/same"]) is None
    # resolve_metadata walks nested resource metadata, including nested URLs.
    nested = resolver.resolve_metadata({"resourceMetadata": {"webUrl": expense_url, "title": "Expense"}})
    assert nested is not None and nested.document_id == "expense-policy"
    assert resolver.resolve_metadata({"title": "no identifier"}) is None


def test_resolver_prefers_direct_metadata_and_continues_past_ambiguous_urls() -> None:
    a = Document(id="a", text="A", uri="https://contoso.test/a", identifiers={"resourceId": "id-a"})
    b = Document(id="b", text="B", uri="https://contoso.test/b", identifiers={"resourceId": "id-b"})
    resolver = DocumentResolver([a, b])
    resolved = resolver.resolve_metadata(
        {
            "webUrl": "https://contoso.test/a",
            "resourceMetadata": {"webUrl": "https://contoso.test/b"},
        }
    )
    assert resolved is not None and resolved.document_id == "a"

    shared_a = Document(
        id="a", text="A", uri="https://contoso.test/shared", identifiers={"resourceId": "id-a"}
    )
    shared_b = Document(
        id="b", text="B", uri="https://contoso.test/shared", identifiers={"resourceId": "id-b"}
    )
    shared = DocumentResolver([shared_a, shared_b])
    result = shared.resolve(candidates=["https://contoso.test/shared", "id-a"])
    assert result is not None and result.document_id == "a"
    assert shared.resolve(candidates=["https://contoso.test/shared"]) is None


@pytest.mark.parametrize("key", ["local-bm25", "local-vector", "local-hybrid", "local-hybrid-rerank"])
def test_local_providers_are_deterministic_and_apply_acl_and_filters(
    workspace: Workspace, key: str
) -> None:
    bundle = tiny_bundle()
    config = default_provider_config(key)
    provider = create_provider(config, workspace=workspace, bundle=bundle)
    alice = AccessContext(principal="alice", groups=["group:all"])
    scoped = make_query(access_context=alice, filters={"department": "Finance"})
    first = provider.execute(scoped, limit=5, timeout_seconds=2.0)
    second = provider.execute(scoped, limit=5, timeout_seconds=2.0)
    assert first.model_dump(exclude={"retrieved_at"}) == second.model_dump(exclude={"retrieved_at"})
    hit_ids = [hit.document_id for hit in first.hits]
    assert "executive-memo" not in hit_ids  # restricted to group:exec, inaccessible to alice
    assert hit_ids[0] == "expense-policy"
    assert all(doc_id in {"expense-policy", "travel-policy"} for doc_id in hit_ids)
    assert first.source_unit == "document"
    assert first.ranking_policy == "provider_order"
    assert first.usage.api_calls == 0
    assert first.cost.basis == "not_billed"
    assert first.cost.amount == 0.0
    assert first.raw_response is None
    assert first.diagnostics["execution_mode"] == "local"
    assert first.diagnostics["visible_documents"] == 1
    assert [hit.rank for hit in first.hits] == list(range(1, len(first.hits) + 1))
    assert all(hit.document_id in {"expense-policy"} for hit in first.hits)

    unfiltered = provider.execute(make_query(access_context=alice), limit=5, timeout_seconds=2.0)
    assert "executive-memo" not in [hit.document_id for hit in unfiltered.hits]
    assert unfiltered.diagnostics["visible_documents"] == 2
    privileged = AccessContext(principal="carol", groups=["group:exec"])
    allowed_exec = provider.execute(
        make_query(access_context=privileged, filters={"department": "Finance"}), limit=5, timeout_seconds=2.0
    )
    assert "executive-memo" in [hit.document_id for hit in allowed_exec.hits]
    # An absent access context is an unrestricted benchmark view by contract;
    # this is documented as a limitation, not silently ACL-trimmed.
    unrestricted = provider.execute(make_query(), limit=5, timeout_seconds=2.0)
    assert "executive-memo" in [hit.document_id for hit in unrestricted.hits]
    assert all(hit.metadata["document"].get("year") in {2023, 2024, 2025} for hit in unrestricted.hits)


@pytest.mark.parametrize("key", ["local-bm25", "local-hybrid", "local-vector"])
def test_local_provider_limits_and_filter_validation(workspace: Workspace, key: str) -> None:
    bundle = tiny_bundle()
    provider = create_provider(default_provider_config(key), workspace=workspace, bundle=bundle)
    with pytest.raises(InvalidFilterError):
        provider.validate_request(make_query(filters={"department__regex": ".*"}), 5)
    with pytest.raises(ProviderInputError):
        provider.validate_request(make_query(), 0)
    response = provider.execute(make_query(filters={"tags__contains": "policy"}), limit=1, timeout_seconds=2.0)
    assert len(response.hits) == 1
    assert response.hits[0].rank == 1
    # Matching filters that exclude every document produce a valid empty set.
    empty = provider.execute(make_query(filters={"department": "Legal"}), limit=5, timeout_seconds=2.0)
    assert empty.hits == []
    assert empty.diagnostics["visible_documents"] == 0
    # Unknown canonical filter field never matches anything.
    unknown = provider.execute(make_query(filters={"nonexistent_field": "x"}), limit=5, timeout_seconds=2.0)
    assert unknown.hits == []


def test_local_validates_filter_syntax_on_request(workspace: Workspace) -> None:
    provider = create_provider(default_provider_config("local-bm25"), workspace=workspace, bundle=tiny_bundle())
    with pytest.raises(InvalidFilterError):
        provider.validate_request(make_query(filters={"year__gte": ["2024"]}), 3)


def test_workiq_rejects_filters_it_cannot_express(workspace: Workspace) -> None:
    config = default_provider_config("workiq-retrieval")
    provider = create_provider(config, workspace=workspace, bundle=tiny_bundle())
    with pytest.raises(UnsupportedCapabilityError, match="metadata-filter"):
        provider.validate_request(make_query(filters={"department": "Finance"}), 5)


def test_clean_display_text_removes_markup_and_control_chars() -> None:
    assert clean_display_text("<b>Hello</b> &amp; <mark>world</mark>\x00\x01") == "Hello &amp; world"
    assert clean_display_text(None) == ""
    assert len(clean_display_text("x" * 10, limit=4)) == 4


@pytest.mark.parametrize(
    ("status", "expected_type", "expected_retry", "retry_after"),
    [
        (401, ProviderAuthError, False, None),
        (403, ProviderAuthError, False, None),
        (429, ProviderRateLimitError, True, 3.0),
        (500, ProviderError, True, None),
        (503, ProviderError, True, None),
        (400, ProviderInputError, False, None),
        (404, ProviderInputError, False, None),
        (418, ProviderInputError, False, None),
    ],
)
def test_http_error_mapping_is_typed_and_never_echoes_entire_body(
    status: int, expected_type: type[Exception], expected_retry: bool, retry_after: float | None
) -> None:
    body = (
        '{"error": {"message": "'
        + ("A" * 900)
        + '"}}'
    ).encode()
    response = HttpResponse(status=status, headers={"retry-after": "3"}, body=body)
    error = map_http_error(response, provider="Test API")
    assert type(error) is expected_type
    assert error.retryable is expected_retry  # type: ignore[attr-defined]
    if isinstance(error, ProviderRateLimitError):
        assert error.retry_after_seconds == retry_after
    assert len(error.message) < 700
    assert "AAAA" * 400 not in error.message
    if isinstance(error, (ProviderAuthError,)):
        assert "Policy denials are not retried" in error.message


def test_error_mapping_ignores_non_json_and_html_bodies_and_bad_retry_after() -> None:
    error = map_http_error(
        HttpResponse(status=429, headers={"Retry-After": "not-a-number"}, body=b"<html>secret body</html>"),
        provider="Test API",
    )
    assert isinstance(error, ProviderRateLimitError)
    assert error.retry_after_seconds is None
    assert "secret body" not in error.message
    error = map_http_error(HttpResponse(status=502, body=b"gateway exploded with internal details"), provider="Test API")
    assert isinstance(error, ProviderError) and error.retryable is True
    assert "gateway exploded" not in error.message
    assert error.http_status == 502

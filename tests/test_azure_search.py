"""Azure AI Search REST adapter: SSRF boundary, auth, payload normalization and fixtures."""

from __future__ import annotations

import json

import pytest

from copilot_rag_benchmark.errors import (
    ProviderError,
    ProviderInputError,
    ProviderRateLimitError,
    UnsupportedCapabilityError,
)
from copilot_rag_benchmark.providers import create_provider, default_provider_config, provider_definitions
from copilot_rag_benchmark.providers.azure_search import AzureSearchProvider, azure_search_capabilities
from copilot_rag_benchmark.providers.http import HttpResponse


def _query(bundle):
    return next(query for query in bundle.queries if not query.filters)


class FakeTransport:
    def __init__(self, response: HttpResponse) -> None:
        self.response = response
        self.calls: list[dict] = []

    def request(self, method, url, *, headers=None, json_body=None, form_body=None, timeout=30.0):
        self.calls.append({"method": method, "url": url, "headers": headers, "json_body": json_body, "timeout": timeout})
        return self.response


def _live_config():
    config = default_provider_config("azure-ai-search")
    return config.model_copy(
        update={
            "id": "azure-it",
            "execution_mode": "live",
            "settings": {
                **config.settings,
                "endpoint": "https://contoso.search.windows.net/",
                "index_name": "it-policies",
            },
        }
    )


def test_azure_live_request_headers_url_normalization_and_cost(workspace, bundle, monkeypatch) -> None:
    query = _query(bundle)
    document = bundle.documents[0]
    transport = FakeTransport(
        HttpResponse(
            status=200,
            body=json.dumps({
                "value": [
                    {
                        "id": document.id,
                        "title": "<b>Synthetic policy</b>",
                        "content": "  Body text  ",
                        "@search.score": 2.25,
                    }
                ]
            }).encode(),
        )
    )
    monkeypatch.setenv("COPILOT_RAG_AZURE_SEARCH_KEY", "azure-query-key-secret")
    provider = create_provider(_live_config(), workspace=workspace, bundle=bundle, transport=transport)
    assert isinstance(provider, AzureSearchProvider)
    response = provider.query(query, limit=3, timeout_seconds=7.0)
    assert len(transport.calls) == 1
    call = transport.calls[0]
    assert call["method"] == "POST"
    assert call["url"] == "https://contoso.search.windows.net/indexes/it-policies/docs/search?api-version=2023-11-01"
    assert call["headers"]["api-key"] == "azure-query-key-secret"
    assert call["json_body"] == {"search": query.text, "top": 3, "queryType": "simple", "count": False}
    assert call["timeout"] == 7.0
    assert response.provider_id == "azure-it" and response.query_id == query.id
    assert response.ranking_policy == "provider_order" and response.source_unit == "document"
    hit = response.hits[0]
    assert hit.document_id == document.id and hit.source_url is None
    assert hit.title == "Synthetic policy" and hit.text == "Body text"
    assert hit.score == 2.25 and hit.score_kind == "provider_score"
    assert response.usage.api_calls == 1
    assert response.cost.amount is None and response.cost.basis == "unknown"
    assert "azure-query-key-secret" not in response.model_dump_json()
    assert response.diagnostics["returned_hits"] == 1
    assert response.diagnostics["metadata_filters_applied"] is False


def test_azure_auth_missing_never_calls_transport(workspace, bundle, monkeypatch) -> None:
    monkeypatch.delenv("COPILOT_RAG_AZURE_SEARCH_KEY", raising=False)
    transport = FakeTransport(HttpResponse(status=200, body=b'{"value":[]}'))
    provider = create_provider(_live_config(), workspace=workspace, bundle=bundle, transport=transport)
    with pytest.raises(ProviderError, match="No Azure AI Search API key") as exc:
        provider.query(_query(bundle), limit=3, timeout_seconds=5)
    assert exc.value.code == "PROVIDER_AUTH_REQUIRED"
    assert transport.calls == []


def test_azure_filters_fail_closed_and_semantic_top_is_capped(workspace, bundle, monkeypatch) -> None:
    query = _query(bundle).model_copy(update={"filters": {"department": "IT"}})
    transport = FakeTransport(HttpResponse(status=200, body=b'{"value":[]}'))
    monkeypatch.setenv("COPILOT_RAG_AZURE_SEARCH_KEY", "key")
    provider = create_provider(_live_config(), workspace=workspace, bundle=bundle, transport=transport)
    with pytest.raises(UnsupportedCapabilityError):
        provider.query(query, limit=3, timeout_seconds=5)
    assert transport.calls == []

    config = _live_config()
    config.settings["query_type"] = "semantic"
    semantic = create_provider(config, workspace=workspace, bundle=bundle, transport=transport)
    semantic.query(_query(bundle), limit=75, timeout_seconds=5)
    assert transport.calls[0]["json_body"]["top"] == 50
    assert transport.calls[0]["json_body"]["queryType"] == "semantic"


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://contoso.search.windows.net",
        "https://evil.example",
        "https://contoso.search.windows.net.evil.example",
        "https://user:pass@contoso.search.windows.net",
        "https://contoso.search.windows.net/path",
        "https://contoso.search.windows.net?x=1",
        "https://.search.windows.net",
    ],
)
def test_azure_live_endpoint_rejects_ssrf_and_malformed_origins(workspace, bundle, endpoint) -> None:
    config = _live_config()
    config.settings["endpoint"] = endpoint
    with pytest.raises(ProviderInputError, match="search.windows.net"):
        create_provider(config, workspace=workspace, bundle=bundle, transport=FakeTransport(HttpResponse(200)))


def test_azure_settings_and_definition_validation(workspace, bundle) -> None:
    assert any(item["key"] == "azure-ai-search" and item["family"] == "custom-rag" for item in provider_definitions())
    caps = azure_search_capabilities(provider_id="azure")
    assert caps.live_verified is False and caps.metadata_filters is False and caps.pagination is False
    for field, value in (("index_name", "bad name"), ("api_version", "latest"), ("query_type", "hybrid"), ("api_key_env", "bad-env"), ("id_field", "bad.field")):
        config = _live_config()
        config.settings[field] = value
        with pytest.raises(ProviderInputError):
            create_provider(config, workspace=workspace, bundle=bundle, transport=FakeTransport(HttpResponse(200)))


def test_azure_fixture_mapping_and_malformed_payloads(workspace, bundle) -> None:
    query = _query(bundle)
    document = bundle.documents[0]
    (workspace.root / "azure_fixture.json").write_text(
        json.dumps({"responses": {query.id: {"value": [{"id": document.id, "title": "T", "content": "C"}]}}}),
        encoding="utf-8",
    )
    config = default_provider_config("azure-ai-search").model_copy(
        update={
            "id": "azure-fixture",
            "execution_mode": "fixture",
            "settings": {"fixture_path": "azure_fixture.json", "index_name": "idx"},
        }
    )
    provider = create_provider(config, workspace=workspace, bundle=bundle)
    response = provider.query(query, limit=5, timeout_seconds=3)
    assert response.hits[0].document_id == document.id and response.hits[0].score is None
    assert response.usage.api_calls is None and response.diagnostics["execution_mode"] == "fixture"
    for raw in ({"value": "nope"}, {"value": [{"title": "missing id"}]}, {"value": [7]}):
        with pytest.raises(ProviderError) as exc:
            provider._normalize(raw, query_id=query.id, limit=5)
        assert exc.value.code == "MALFORMED_PROVIDER_RESPONSE"


def test_azure_429_honors_retry_after(workspace, bundle, monkeypatch) -> None:
    monkeypatch.setenv("COPILOT_RAG_AZURE_SEARCH_KEY", "key")
    transport = FakeTransport(HttpResponse(status=429, headers={"Retry-After": "3"}, body=b'{"error":{"message":"slow down"}}'))
    provider = create_provider(_live_config(), workspace=workspace, bundle=bundle, transport=transport)
    with pytest.raises(ProviderRateLimitError) as exc:
        provider.query(_query(bundle), limit=3, timeout_seconds=5)
    assert exc.value.retry_after_seconds == 3.0
    assert "slow down" in str(exc.value)

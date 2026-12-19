"""Declarative custom REST adapter: explicit mapping, auth env, SSRF boundary and fixtures."""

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
from copilot_rag_benchmark.providers.custom_rest import CustomRestProvider, custom_rest_capabilities
from copilot_rag_benchmark.providers.http import HttpResponse


class FakeTransport:
    def __init__(self, response: HttpResponse) -> None:
        self.response = response
        self.calls: list[dict] = []

    def request(self, method, url, *, headers=None, json_body=None, form_body=None, timeout=30.0):
        self.calls.append({"method": method, "url": url, "headers": headers, "json_body": json_body, "timeout": timeout})
        return self.response


def _query(bundle):
    return next(query for query in bundle.queries if not query.filters)


def _config(**settings):
    base = default_provider_config("custom-rest")
    merged = {
        **base.settings,
        "endpoint": "https://93.184.216.34/v1/search",
        **settings,
    }
    return base.model_copy(update={"id": "rest-one", "execution_mode": "live", "settings": merged})


def test_custom_rest_generic_post_mapping_auth_and_order(workspace, bundle, monkeypatch) -> None:
    query = _query(bundle)
    document = bundle.documents[0]
    transport = FakeTransport(
        HttpResponse(
            200,
            body=json.dumps({
                "data": {
                    "items": [
                        {"doc": {"id": document.id, "title": "<b>Title</b>"}, "snippet": "  passage  ", "link": document.uri, "rank_score": 0.75},
                        {"doc": {"id": "unmapped-id"}, "snippet": "second"},
                    ]
                }
            }).encode(),
        )
    )
    monkeypatch.setenv("CUSTOM_REST_KEY", "rest-secret-value")
    config = _config(
        request_preset="generic", method="POST", query_field="prompt", top_field="limit",
        items_path="data.items", id_field="doc.id", title_field="doc.title",
        text_field="snippet", url_field="link", score_field="rank_score",
        auth_env="CUSTOM_REST_KEY", auth_header="X-API-Key", auth_scheme="Token",
    )
    provider = create_provider(config, workspace=workspace, bundle=bundle, transport=transport)
    assert isinstance(provider, CustomRestProvider)
    response = provider.query(query, limit=2, timeout_seconds=6.0)
    call = transport.calls[0]
    assert call["method"] == "POST" and call["url"] == "https://93.184.216.34/v1/search"
    assert call["json_body"] == {"prompt": query.text, "limit": 2}
    assert call["headers"]["X-API-Key"] == "Token rest-secret-value"
    assert call["headers"]["Content-Type"] == "application/json"
    assert call["timeout"] == 6.0
    assert response.provider_id == "rest-one" and response.ranking_policy == "provider_order"
    assert [hit.rank for hit in response.hits] == [1, 2]
    first = response.hits[0]
    assert first.document_id == document.id and first.title == "Title" and first.text == "passage"
    assert first.score == 0.75 and first.score_kind == "provider_score"
    assert response.hits[1].document_id is None and response.hits[1].score is None
    assert response.usage.api_calls == 1 and response.cost.amount is None
    assert "rest-secret-value" not in response.model_dump_json()


def test_custom_rest_openai_preset_and_get_encoding(workspace, bundle, monkeypatch) -> None:
    transport = FakeTransport(HttpResponse(200, body=b'{"results":[]}'))
    monkeypatch.setenv("COPILOT_RAG_REST_API_KEY", "abc")
    openai = create_provider(
        _config(request_preset="openai-compatible", model="retriever-v1"),
        workspace=workspace, bundle=bundle, transport=transport,
    )
    openai.query(_query(bundle), limit=4, timeout_seconds=5)
    call = transport.calls[0]
    assert call["json_body"] == {"model": "retriever-v1", "input": _query(bundle).text, "top_k": 4}
    assert call["headers"]["Authorization"] == "Bearer abc"

    get = create_provider(
        _config(method="GET", query_param="q", top_param="n", auth_env=""),
        workspace=workspace, bundle=bundle, transport=transport,
    )
    get.query(_query(bundle), limit=5, timeout_seconds=5)
    call = transport.calls[1]
    assert call["method"] == "GET" and call["json_body"] is None
    assert call["url"].startswith("https://93.184.216.34/v1/search?q=")
    assert "&n=5" in call["url"] and "Authorization" not in call["headers"]


def test_custom_rest_missing_credential_never_calls_and_empty_auth_disables(workspace, bundle, monkeypatch) -> None:
    monkeypatch.delenv("CUSTOM_REST_KEY", raising=False)
    transport = FakeTransport(HttpResponse(200, body=b'{"results":[]}'))
    provider = create_provider(_config(auth_env="CUSTOM_REST_KEY"), workspace=workspace, bundle=bundle, transport=transport)
    with pytest.raises(ProviderError, match="No custom REST credential") as exc:
        provider.query(_query(bundle), limit=2, timeout_seconds=5)
    assert exc.value.code == "PROVIDER_AUTH_REQUIRED" and transport.calls == []


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://93.184.216.34/v1/search",
        "https://127.0.0.1/v1/search",
        "https://10.0.0.8/v1/search",
        "https://169.254.169.254/latest/meta-data",
        "https://[::1]/v1/search",
        "https://0.0.0.0/v1/search",
        "https://localhost/v1/search",
        "https://service.internal/v1/search",
        "https://user:pass@93.184.216.34/v1/search",
        "https://93.184.216.34/v1/search#fragment",
    ],
)
def test_custom_rest_rejects_ssrf_and_unsafe_endpoints(workspace, bundle, endpoint) -> None:
    with pytest.raises(ProviderInputError):
        create_provider(_config(endpoint=endpoint), workspace=workspace, bundle=bundle, transport=FakeTransport(HttpResponse(200)))


def test_custom_rest_filters_fail_closed_and_setting_validation(workspace, bundle, monkeypatch) -> None:
    monkeypatch.setenv("COPILOT_RAG_REST_API_KEY", "key")
    transport = FakeTransport(HttpResponse(200, body=b'{"results":[]}'))
    provider = create_provider(_config(), workspace=workspace, bundle=bundle, transport=transport)
    filtered = _query(bundle).model_copy(update={"filters": {"department": "IT"}})
    with pytest.raises(UnsupportedCapabilityError):
        provider.query(filtered, limit=2, timeout_seconds=5)
    assert transport.calls == []
    caps = custom_rest_capabilities(provider_id="x")
    assert caps.metadata_filters is False and caps.pagination is False and caps.live_verified is False
    assert any(item["key"] == "custom-rest" and item["family"] == "custom-rag" for item in provider_definitions())
    for bad in (
        {"request_preset": "other"}, {"request_preset": "openai-compatible", "method": "GET"},
        {"method": "DELETE"}, {"query_field": "bad field"}, {"items_path": "a..b"},
        {"items_path": "a.0"}, {"auth_env": "bad-env"}, {"auth_header": "Bad Header"},
        {"auth_scheme": "bad scheme"}, {"id_field": ""},
    ):
        with pytest.raises(ProviderInputError):
            create_provider(_config(**bad), workspace=workspace, bundle=bundle, transport=transport)


def test_custom_rest_fixture_mapping_malformed_and_429(workspace, bundle, monkeypatch) -> None:
    query = _query(bundle)
    document = bundle.documents[0]
    (workspace.root / "rest_fixture.json").write_text(
        json.dumps({"responses": {query.id: {"data": {"items": [{"id": document.id, "title": "F"}]}}}}),
        encoding="utf-8",
    )
    config = default_provider_config("custom-rest").model_copy(
        update={
            "id": "rest-fixture", "execution_mode": "fixture",
            "settings": {"fixture_path": "rest_fixture.json", "items_path": "data.items"},
        }
    )
    provider = create_provider(config, workspace=workspace, bundle=bundle)
    response = provider.query(query, limit=3, timeout_seconds=5)
    assert response.hits[0].document_id == document.id and response.hits[0].text == ""
    assert response.usage.api_calls is None and response.diagnostics["execution_mode"] == "fixture"
    for raw in ({}, {"results": "not-array"}, {"results": [7]}, {"results": [{"title": "missing id"}]}, {"results": [{"id": True}]}):
        with pytest.raises(ProviderError) as exc:
            provider._normalize(raw, query_id=query.id, limit=3)
        assert exc.value.code == "MALFORMED_PROVIDER_RESPONSE"
    monkeypatch.setenv("COPILOT_RAG_REST_API_KEY", "key")
    limited = create_provider(
        _config(), workspace=workspace, bundle=bundle,
        transport=FakeTransport(HttpResponse(429, headers={"Retry-After": "4"}, body=b'{"error":{"message":"quota"}}')),
    )
    with pytest.raises(ProviderRateLimitError) as exc:
        limited.query(query, limit=2, timeout_seconds=5)
    assert exc.value.retry_after_seconds == 4.0 and "quota" in str(exc.value)

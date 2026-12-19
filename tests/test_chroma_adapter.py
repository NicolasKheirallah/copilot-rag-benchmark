"""Fixture/live-transport contracts for minimal Chroma v2 REST adapter."""

from __future__ import annotations

import json

import pytest

from copilot_rag_benchmark.errors import ProviderError, ProviderInputError
from copilot_rag_benchmark.models import ProviderConfig, Query
from copilot_rag_benchmark.providers import default_provider_config, provider_definitions
from copilot_rag_benchmark.providers.chroma import ChromaProvider, chroma_capabilities


def _config(**settings):
    base = dict(default_provider_config("chroma-rest").settings)
    base.update(settings)
    return ProviderConfig(id="chr1", provider="chroma-rest", name="Chroma", execution_mode="fixture", settings=base)


def test_chroma_fixture_normalizes_documents_metadata_distance_and_order() -> None:
    fixture = {"q1": {
        "ids": [["doc-a", "doc-b"]],
        "documents": [["first body", "second body"]],
        "metadatas": [[{"title": "Alpha", "url": "https://example.test/a"}, {"title": "Beta"}]],
        "distances": [[0.1, 0.6]],
    }}
    provider = ChromaProvider(_config(), chroma_capabilities(provider_id="chr1", execution_mode="fixture"), fixture_responses=fixture)
    response = provider.execute(Query(id="q1", text="hello"), limit=5, timeout_seconds=10)
    assert response.ranking_policy == "provider_order" and len(response.hits) == 2
    assert [hit.native_ids["id"] for hit in response.hits] == ["doc-a", "doc-b"]
    assert [round(hit.score, 2) for hit in response.hits] == [0.9, 0.4]
    assert response.hits[0].title == "Alpha" and response.hits[0].text == "first body"
    assert response.diagnostics["execution_mode"] == "fixture"
    assert response.cost.basis == "unknown" and response.usage.api_calls is None
    with pytest.raises(ProviderError, match="Fixture response is missing"):
        provider.execute(Query(id="missing", text="x"), limit=1, timeout_seconds=10)


def test_chroma_malformed_and_config_validation() -> None:
    item = next(item for item in provider_definitions() if item["key"] == "chroma-rest")
    assert item["family"] == "custom-rag" and item["credential_env"] == "COPILOT_RAG_CHROMA_KEY"
    assert item["live_verified"] is False
    bad = {"q1": {"ids": [["a"]], "documents": [["x"]], "metadatas": [[]], "distances": [[0.1]]}}
    provider = ChromaProvider(_config(), chroma_capabilities(provider_id="chr1", execution_mode="fixture"), fixture_responses=bad)
    with pytest.raises(ProviderError, match="lengths differ"):
        provider.execute(Query(id="q1", text="hello"), limit=5, timeout_seconds=10)
    with pytest.raises(ProviderInputError, match="collection"):
        ChromaProvider(_config(collection="bad collection"), chroma_capabilities(provider_id="chr1", execution_mode="fixture"))
    with pytest.raises(ProviderInputError, match="embedding_dimensions"):
        ChromaProvider(_config(embedding_dimensions=0), chroma_capabilities(provider_id="chr1", execution_mode="fixture"))
    with pytest.raises(ProviderInputError, match="https"):
        ChromaProvider(
            ProviderConfig(id="chr1", provider="chroma-rest", name="C", execution_mode="live",
                           settings={"endpoint": "http://localhost:8000", "collection": "docs"}),
            chroma_capabilities(provider_id="chr1", execution_mode="live"),
        )


class _Response:
    def __init__(self, payload):
        self.status = 200
        self._payload = payload

    def json(self):
        return self._payload


class _Transport:
    def __init__(self):
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        if method == "GET":
            return _Response({"id": "uuid-collection-1", "name": "docs"})
        body = kwargs["json_body"]
        assert len(body["query_embeddings"][0]) == 32
        return _Response({
            "ids": [["point-1"]], "documents": [["live body"]],
            "metadatas": [[{"title": "Live"}]], "distances": [[0.25]],
        })


def test_chroma_live_transport_resolves_collection_then_queries_id(monkeypatch) -> None:
    monkeypatch.setenv("COPILOT_RAG_CHROMA_KEY", "secret-token")
    transport = _Transport()
    provider = ChromaProvider(
        ProviderConfig(id="chr1", provider="chroma-rest", name="C", execution_mode="live",
                       settings={"endpoint": "https://93.184.216.34", "collection": "docs",
                                 "embedding_dimensions": 32, "tenant": "t1", "database": "d1"}),
        chroma_capabilities(provider_id="chr1", execution_mode="live"), transport=transport,
    )
    response = provider.execute(Query(id="q1", text="hello"), limit=5, timeout_seconds=10)
    assert response.usage.api_calls == 1 and response.hits[0].score == pytest.approx(0.75)
    assert [call[:2] for call in transport.calls] == [
        ("GET", "https://93.184.216.34/api/v2/tenants/t1/databases/d1/collections/docs"),
        ("POST", "https://93.184.216.34/api/v2/tenants/t1/databases/d1/collections/uuid-collection-1/query"),
    ]
    assert transport.calls[0][2]["headers"]["Authorization"] == "Bearer secret-token"
    assert "secret-token" not in json.dumps(response.diagnostics)
    monkeypatch.delenv("COPILOT_RAG_CHROMA_KEY")
    with pytest.raises(ProviderError, match="No Chroma token"):
        provider.execute(Query(id="q1", text="hello"), limit=5, timeout_seconds=10)

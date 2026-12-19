"""Fixture contracts for Qdrant points/query REST adapter."""

from __future__ import annotations

import pytest

from copilot_rag_benchmark.errors import ProviderError, ProviderInputError
from copilot_rag_benchmark.models import ProviderConfig, Query
from copilot_rag_benchmark.providers import default_provider_config, provider_definitions
from copilot_rag_benchmark.providers.qdrant import QdrantProvider, qdrant_capabilities


def _config(**settings):
    base = dict(default_provider_config("qdrant-rest").settings)
    base.update(settings)
    return ProviderConfig(id="qdr1", provider="qdrant-rest", name="Qdrant", execution_mode="fixture", settings=base)


def test_qdrant_fixture_normalizes_points_and_payload_fields() -> None:
    fixture = {"q1": {"result": {"points": [
        {"id": 42, "score": 0.9, "payload": {"title": "Alpha", "content": "first body", "url": "https://example.test/a", "meta": {"rank": 1}}},
        {"id": "doc-b", "score": 0.4, "payload": {"title": "Beta", "content": "second body"}},
    ]}}}
    provider = QdrantProvider(_config(), qdrant_capabilities(provider_id="qdr1", execution_mode="fixture"), fixture_responses=fixture)
    response = provider.execute(Query(id="q1", text="hello"), limit=5, timeout_seconds=10)
    assert response.ranking_policy == "provider_order" and len(response.hits) == 2
    assert [hit.native_ids["id"] for hit in response.hits] == ["42", "doc-b"]
    assert [hit.score for hit in response.hits] == [0.9, 0.4]
    assert response.hits[0].title == "Alpha" and response.hits[0].text == "first body"
    assert response.diagnostics["execution_mode"] == "fixture"
    assert response.diagnostics["query_embedding_dimensions"] == 512
    assert response.cost.basis == "unknown" and response.usage.api_calls is None
    with pytest.raises(ProviderError, match="Fixture response is missing"):
        provider.execute(Query(id="missing", text="x"), limit=1, timeout_seconds=10)


def test_qdrant_malformed_and_config_validation() -> None:
    item = next(item for item in provider_definitions() if item["key"] == "qdrant-rest")
    assert item["family"] == "custom-rag" and item["credential_env"] == "COPILOT_RAG_QDRANT_KEY"
    assert item["live_verified"] is False
    provider = QdrantProvider(_config(), qdrant_capabilities(provider_id="qdr1", execution_mode="fixture"), fixture_responses={"q1": {"result": {"points": "bad"}}})
    with pytest.raises(ProviderError, match="result.points"):
        provider.execute(Query(id="q1", text="hello"), limit=5, timeout_seconds=10)
    with pytest.raises(ProviderInputError, match="settings.collection"):
        QdrantProvider(_config(collection="bad collection"), qdrant_capabilities(provider_id="qdr1", execution_mode="fixture"))
    with pytest.raises(ProviderInputError, match="embedding_dimensions"):
        QdrantProvider(_config(embedding_dimensions=0), qdrant_capabilities(provider_id="qdr1", execution_mode="fixture"))
    with pytest.raises(ProviderInputError, match="https"):
        QdrantProvider(
            ProviderConfig(id="qdr1", provider="qdrant-rest", name="Q", execution_mode="live",
                           settings={"endpoint": "http://localhost:6333", "collection": "docs"}),
            qdrant_capabilities(provider_id="qdr1", execution_mode="live"),
        )
    live = QdrantProvider(
        ProviderConfig(id="qdr1", provider="qdrant-rest", name="Q", execution_mode="live",
                       settings={"endpoint": "https://93.184.216.34", "collection": "docs"}),
        qdrant_capabilities(provider_id="qdr1", execution_mode="live"),
    )
    assert live.collection == "docs"

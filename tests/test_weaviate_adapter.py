"""Fixture contracts for Weaviate GraphQL nearVector adapter."""

from __future__ import annotations

import pytest

from copilot_rag_benchmark.errors import ProviderError, ProviderInputError
from copilot_rag_benchmark.models import ProviderConfig, Query
from copilot_rag_benchmark.providers import default_provider_config, provider_definitions
from copilot_rag_benchmark.providers.weaviate import WeaviateProvider, weaviate_capabilities


def _config(**settings):
    base = dict(default_provider_config("weaviate-rest").settings)
    base.update(settings)
    return ProviderConfig(id="wea1", provider="weaviate-rest", name="Weaviate", execution_mode="fixture", settings=base)


def test_weaviate_fixture_normalizes_additional_distance_and_properties() -> None:
    fixture = {"q1": {"data": {"Get": {"FixtureDocument": [
        {"doc_id": "doc-a", "title": "Alpha", "content": "first body", "url": "https://example.test/a", "_additional": {"id": "uuid-a", "distance": 0.1}},
        {"doc_id": "doc-b", "title": "Beta", "content": "second body", "_additional": {"id": "uuid-b", "distance": 0.6}},
    ]}}}}
    provider = WeaviateProvider(_config(id_field="doc_id"), weaviate_capabilities(provider_id="wea1", execution_mode="fixture"), fixture_responses=fixture)
    response = provider.execute(Query(id="q1", text="hello"), limit=5, timeout_seconds=10)
    assert response.ranking_policy == "provider_order" and len(response.hits) == 2
    assert [hit.native_ids["doc_id"] for hit in response.hits] == ["doc-a", "doc-b"]
    assert [round(hit.score, 2) for hit in response.hits] == [0.9, 0.4]
    assert response.hits[0].title == "Alpha" and response.hits[0].text == "first body"
    assert response.diagnostics["execution_mode"] == "fixture"
    assert response.cost.basis == "unknown" and response.usage.api_calls is None
    with pytest.raises(ProviderError, match="Fixture response is missing"):
        provider.execute(Query(id="missing", text="x"), limit=1, timeout_seconds=10)


def test_weaviate_graphql_query_malformed_and_config_validation() -> None:
    provider = WeaviateProvider(_config(), weaviate_capabilities(provider_id="wea1", execution_mode="fixture"), fixture_responses={"q1": {"data": {"Get": {"FixtureDocument": "bad"}}}})
    assert "nearVector:{vector:[" in provider._query_text([0.5, -0.5], 3)
    with pytest.raises(ProviderError, match="data.Get"):
        provider.execute(Query(id="q1", text="hello"), limit=5, timeout_seconds=10)
    item = next(item for item in provider_definitions() if item["key"] == "weaviate-rest")
    assert item["family"] == "custom-rag" and item["credential_env"] == "COPILOT_RAG_WEAVIATE_KEY"
    assert item["live_verified"] is False
    with pytest.raises(ProviderInputError, match="class_name"):
        WeaviateProvider(_config(class_name="bad class"), weaviate_capabilities(provider_id="wea1", execution_mode="fixture"))
    with pytest.raises(ProviderInputError, match="embedding_dimensions"):
        WeaviateProvider(_config(embedding_dimensions=0), weaviate_capabilities(provider_id="wea1", execution_mode="fixture"))
    with pytest.raises(ProviderInputError, match="https"):
        WeaviateProvider(
            ProviderConfig(id="wea1", provider="weaviate-rest", name="W", execution_mode="live",
                           settings={"endpoint": "http://localhost:8080", "class_name": "Document"}),
            weaviate_capabilities(provider_id="wea1", execution_mode="live"),
        )
    live = WeaviateProvider(
        ProviderConfig(id="wea1", provider="weaviate-rest", name="W", execution_mode="live",
                       settings={"endpoint": "https://93.184.216.34", "class_name": "Document"}),
        weaviate_capabilities(provider_id="wea1", execution_mode="live"),
    )
    assert live.class_name == "Document"

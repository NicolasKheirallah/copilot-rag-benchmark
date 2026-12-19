"""Fixture contracts for the OpenSearch/Elasticsearch-compatible REST adapter."""

from __future__ import annotations

import pytest

from copilot_rag_benchmark.errors import ProviderError, ProviderInputError
from copilot_rag_benchmark.models import ProviderConfig, Query
from copilot_rag_benchmark.providers import default_provider_config, provider_definitions
from copilot_rag_benchmark.providers.opensearch import OpenSearchProvider, opensearch_capabilities


def _config(**settings):
    base = dict(default_provider_config("opensearch-rest").settings)
    base.update(settings)
    return ProviderConfig(id="os1", provider="opensearch-rest", name="OS", execution_mode="fixture", settings=base)


def test_opensearch_fixture_normalizes_hits_order_and_scores() -> None:
    fixture = {"q1": {"hits": {"hits": [
        {"_index": "docs", "_id": "doc-a", "_score": 4.2, "_source": {"title": "Alpha", "content": "first body", "url": "https://example.test/a"}},
        {"_index": "docs", "_id": "doc-b", "_score": 1.5, "_source": {"title": "Beta", "content": "second body"}},
    ]}}}
    provider = OpenSearchProvider(_config(), opensearch_capabilities(provider_id="os1", execution_mode="fixture"), fixture_responses=fixture)
    response = provider.execute(Query(id="q1", text="hello"), limit=5, timeout_seconds=10)
    assert response.ranking_policy == "provider_order" and len(response.hits) == 2
    assert [hit.native_ids["_id"] for hit in response.hits] == ["doc-a", "doc-b"]
    assert [hit.score for hit in response.hits] == [4.2, 1.5]
    assert response.hits[0].title == "Alpha" and response.hits[0].text == "first body"
    assert response.diagnostics["execution_mode"] == "fixture"
    assert response.cost.basis == "unknown" and response.usage.api_calls is None
    with pytest.raises(ProviderError, match="Fixture response is missing"):
        provider.execute(Query(id="missing", text="x"), limit=1, timeout_seconds=10)


def test_opensearch_definitions_config_and_malformed_contracts() -> None:
    item = next(item for item in provider_definitions() if item["key"] == "opensearch-rest")
    assert item["family"] == "custom-rag" and item["credential_env"] == "COPILOT_RAG_OPENSEARCH_KEY"
    assert item["live_verified"] is False
    bad = {"q1": {"hits": {"not": "list"}}}
    provider = OpenSearchProvider(_config(), opensearch_capabilities(provider_id="os1", execution_mode="fixture"), fixture_responses=bad)
    with pytest.raises(ProviderError, match="hits.hits"):
        provider.execute(Query(id="q1", text="hello"), limit=5, timeout_seconds=10)
    with pytest.raises(ProviderInputError, match="lowercase settings.index"):
        OpenSearchProvider(_config(index="BAD INDEX"), opensearch_capabilities(provider_id="os1", execution_mode="fixture"))
    with pytest.raises(ProviderInputError, match="safe field names"):
        OpenSearchProvider(_config(query_fields=["title;drop"]), opensearch_capabilities(provider_id="os1", execution_mode="fixture"))
    with pytest.raises(ProviderInputError, match="https"):
        OpenSearchProvider(
            ProviderConfig(id="os1", provider="opensearch-rest", name="OS", execution_mode="live",
                           settings={"endpoint": "http://localhost:9200", "index": "docs"}),
            opensearch_capabilities(provider_id="os1", execution_mode="live"),
        )
    live = OpenSearchProvider(
        ProviderConfig(id="os1", provider="opensearch-rest", name="OS", execution_mode="live",
                       settings={"endpoint": "https://93.184.216.34", "index": "docs"}),
        opensearch_capabilities(provider_id="os1", execution_mode="live"),
    )
    assert live.index == "docs"

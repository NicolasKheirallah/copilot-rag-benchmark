"""Fixture and fake-psycopg contracts for the optional pgvector adapter."""

from __future__ import annotations

import sys
import types

import pytest

from copilot_rag_benchmark.errors import ProviderError, ProviderInputError
from copilot_rag_benchmark.models import ProviderConfig, Query
from copilot_rag_benchmark.providers import default_provider_config, provider_definitions
from copilot_rag_benchmark.providers.pgvector import PgVectorProvider, pgvector_capabilities


def _config(**settings):
    base = dict(default_provider_config("pgvector").settings)
    base.update(settings)
    return ProviderConfig(id="pg1", provider="pgvector", name="pgvector", execution_mode="fixture", settings=base)


def test_pgvector_fixture_normalizes_rows_and_orders_by_provider_order() -> None:
    fixture = {"q1": {"rows": [
        ("doc-a", "Alpha", "first body", "https://example.test/a", 0.1),
        {"id": "doc-b", "title": "Beta", "content": "second body", "url": None, "distance": 0.6},
    ]}}
    provider = PgVectorProvider(_config(), pgvector_capabilities(provider_id="pg1", execution_mode="fixture"), fixture_responses=fixture)
    response = provider.execute(Query(id="q1", text="hello"), limit=5, timeout_seconds=10)
    assert response.ranking_policy == "provider_order" and len(response.hits) == 2
    assert [hit.native_ids["id"] for hit in response.hits] == ["doc-a", "doc-b"]
    assert [round(hit.score, 2) for hit in response.hits] == [0.9, 0.4]
    assert response.hits[0].title == "Alpha" and response.hits[0].text == "first body"
    assert response.diagnostics["execution_mode"] == "fixture"
    assert response.cost.basis == "unknown" and response.usage.api_calls is None
    with pytest.raises(ProviderError, match="Fixture response is missing"):
        provider.execute(Query(id="missing", text="x"), limit=1, timeout_seconds=10)


def test_pgvector_malformed_and_config_validation() -> None:
    item = next(item for item in provider_definitions() if item["key"] == "pgvector")
    assert item["family"] == "custom-rag" and item["credential_env"] == "COPILOT_RAG_PGVECTOR_DSN"
    assert item["live_verified"] is False
    provider = PgVectorProvider(_config(), pgvector_capabilities(provider_id="pg1", execution_mode="fixture"), fixture_responses={"q1": {"rows": [("only", "two")]}})
    with pytest.raises(ProviderError, match="five columns"):
        provider.execute(Query(id="q1", text="hello"), limit=5, timeout_seconds=10)
    with pytest.raises(ProviderInputError, match="settings.table"):
        PgVectorProvider(_config(table="bad;drop"), pgvector_capabilities(provider_id="pg1", execution_mode="fixture"))
    with pytest.raises(ProviderInputError, match="embedding_dimensions"):
        PgVectorProvider(_config(embedding_dimensions=0), pgvector_capabilities(provider_id="pg1", execution_mode="fixture"))
    with pytest.raises(ProviderInputError, match="SQL identifier"):
        PgVectorProvider(_config(content_column="bad-col"), pgvector_capabilities(provider_id="pg1", execution_mode="fixture"))


def test_pgvector_fake_psycopg_driver_executes_cosine_query(monkeypatch) -> None:
    calls = []

    class Cursor:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def execute(self, sql, params):
            calls.append((sql, params))
        def fetchall(self):
            return [("doc-a", "Alpha", "first body", None, 0.2)]

    class Connection:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def cursor(self): return Cursor()

    monkeypatch.setitem(sys.modules, "psycopg", types.SimpleNamespace(connect=lambda dsn, connect_timeout: (calls.append(("dsn", dsn, connect_timeout)), Connection())[1]))
    monkeypatch.setenv("COPILOT_RAG_PGVECTOR_DSN", "postgresql://user:pass@db.internal/pgvector")
    provider = PgVectorProvider(
        ProviderConfig(id="pg1", provider="pgvector", name="pg", execution_mode="live",
                       settings={"table": "public.documents", "embedding_dimensions": 32,
                                 "embedding_column": "vec", "content_column": "body"}),
        pgvector_capabilities(provider_id="pg1", execution_mode="live"),
    )
    response = provider.execute(Query(id="q1", text="hello"), limit=5, timeout_seconds=7)
    assert calls[0][0] == "dsn" and calls[0][2] == 7
    assert calls[1][0].startswith("SELECT id AS id, title AS title, body AS content, url AS url")
    assert "vec <=> %s::vector" in calls[1][0] and "LIMIT %s" in calls[1][0]
    assert len(calls[1][1][0].strip("[]").split(",")) == 32 and calls[1][1][2] == 5
    assert response.hits[0].score == pytest.approx(0.8)
    assert "postgresql://" not in str(response.diagnostics) and response.usage.api_calls == 1
    monkeypatch.delenv("COPILOT_RAG_PGVECTOR_DSN")
    with pytest.raises(ProviderError, match="No PostgreSQL DSN"):
        provider.execute(Query(id="q1", text="hello"), limit=5, timeout_seconds=7)
    monkeypatch.setenv("COPILOT_RAG_PGVECTOR_DSN", "postgresql://x/y")
    monkeypatch.setitem(sys.modules, "psycopg", None)
    with pytest.raises(ProviderError, match="requires the optional psycopg"):
        provider.execute(Query(id="q1", text="hello"), limit=5, timeout_seconds=7)

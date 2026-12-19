"""Optional pgvector adapter through psycopg (fixture or injected/live DB path)."""

from __future__ import annotations

import math
import os
import re
from typing import Any

from ..errors import ProviderError, ProviderInputError
from ..models import (
    CostObservation,
    ProviderCapabilities,
    ProviderConfig,
    Query,
    RetrievalResponse,
    RetrievedHit,
    UsageObservation,
)
from .base import Provider
from .local_rag import HashingEmbedder
from .microsoft_common import clean_display_text
from .resolver import DocumentResolver

_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_TABLE_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}(?:\.[A-Za-z_][A-Za-z0-9_]{0,63}){0,2}$")
_ENV_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")


def pgvector_capabilities(*, provider_id: str, execution_mode: str = "live") -> ProviderCapabilities:
    return ProviderCapabilities(
        provider_id=provider_id,
        display_name="pgvector (PostgreSQL)" + (" (fixture)" if execution_mode == "fixture" else ""),
        family="custom-rag",
        description=(
            "Optional pgvector adapter using psycopg and deterministic local hashing query embeddings. "
            "Only tables indexed with matching vectors are meaningful; cosine distance maps to 1-distance."
        ),
        document_retrieval=True, metadata_filters=False, pagination=False, relevance_scores=True,
        score_semantics="provider_defined: 1 - pgvector cosine distance (embedding/index dependent)",
        citations=False, permission_trimming="unverified", cost_metadata=False, freshness_metadata=False,
        max_top_k=1000, result_unit="document", ranking_policy="provider_order",
        auth_requirements="PostgreSQL connection DSN in an explicitly named environment variable; psycopg extra required.",
        licensing="PostgreSQL/pgvector deployment and hosting terms apply; not estimated.",
        maturity="unverified", live_verified=False,
        notes=[
            "Fixture responses validate mapping only; no live PostgreSQL/pgvector database was verified.",
            "No metadata filter mapping or pagination; filtered requests fail closed.",
            "Query vectors use deterministic hashing dimensions; table vectors must match dimensions.",
        ],
    )


class PgVectorProvider(Provider):
    def __init__(
        self,
        config: ProviderConfig,
        capabilities: ProviderCapabilities,
        *,
        resolver: DocumentResolver | None = None,
        fixture_responses: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(config, capabilities)
        self.resolver = resolver
        self.fixture_responses = fixture_responses
        settings = config.settings
        self.table = str(settings.get("table", "")).strip()
        if not self.table and config.execution_mode == "fixture":
            self.table = "documents"
        dm = settings.get("embedding_dimensions", 512)
        if isinstance(dm, bool) or not isinstance(dm, int) or not 32 <= dm <= 8192:
            raise ProviderInputError("embedding_dimensions must be an integer from 32 to 8192.")
        self.embedder = HashingEmbedder(dm)
        self.id_column = str(settings.get("id_column", "id")).strip()
        self.title_column = str(settings.get("title_column", "title")).strip()
        self.content_column = str(settings.get("content_column", "content")).strip()
        self.url_column = str(settings.get("url_column", "url")).strip()
        self.embedding_column = str(settings.get("embedding_column", "embedding")).strip()
        self.dsn_env = str(settings.get("dsn_env", "COPILOT_RAG_PGVECTOR_DSN")).strip()
        if not _TABLE_RE.fullmatch(self.table):
            raise ProviderInputError("pgvector adapter requires a safe settings.table identifier.")
        for label, value in (("id_column", self.id_column), ("title_column", self.title_column),
                             ("content_column", self.content_column), ("url_column", self.url_column),
                             ("embedding_column", self.embedding_column)):
            if not _IDENT_RE.fullmatch(value):
                raise ProviderInputError(f"{label} must be a safe SQL identifier.")
        if not _ENV_RE.fullmatch(self.dsn_env):
            raise ProviderInputError("dsn_env must be an environment variable name.")

    def _sql(self) -> str:
        return (
            f"SELECT {self.id_column} AS id, {self.title_column} AS title, "
            f"{self.content_column} AS content, {self.url_column} AS url, "
            f"({self.embedding_column} <=> %s::vector) AS distance "
            f"FROM {self.table} ORDER BY {self.embedding_column} <=> %s::vector LIMIT %s"
        )

    def execute(self, query: Query, *, limit: int, timeout_seconds: float) -> RetrievalResponse:
        top = min(limit, 1000)
        vector = self.embedder.encode([query.text])[0]
        mode = "live"
        if self.fixture_responses is not None:
            mode = "fixture"
            if query.id not in self.fixture_responses:
                raise ProviderError(f"Fixture response is missing for query '{query.id}'.", code="FIXTURE_MISSING")
            raw = self.fixture_responses[query.id]
            if not isinstance(raw, dict) or not isinstance(raw.get("rows"), list):
                raise ProviderError("Fixture response must be an object with a rows array.", code="FIXTURE_INVALID")
        else:
            dsn = os.environ.get(self.dsn_env, "").strip()
            if not dsn:
                raise ProviderError(
                    f"No PostgreSQL DSN found in environment variable {self.dsn_env}.",
                    code="PROVIDER_AUTH_REQUIRED",
                )
            try:
                import psycopg  # type: ignore[import-not-found]
            except ImportError as exc:
                raise ProviderError(
                    "pgvector adapter requires the optional psycopg dependency.", code="PGVECTOR_DEPENDENCY_MISSING"
                ) from exc
            vector_literal = "[" + ",".join(f"{value:.9f}" for value in vector) + "]"
            try:
                with psycopg.connect(dsn, connect_timeout=max(1, int(timeout_seconds))) as connection, connection.cursor() as cursor:
                    cursor.execute(self._sql(), (vector_literal, vector_literal, top))
                    rows = cursor.fetchall()
            except Exception as exc:
                raise ProviderError(
                    f"pgvector query failed: {type(exc).__name__}", code="PGVECTOR_QUERY_FAILED"
                ) from exc
            raw = {"rows": rows}
        hits = self._normalize(raw, query_id=query.id, limit=limit)
        return RetrievalResponse(
            provider_id=self.config.id, query_id=query.id, hits=hits, ranking_policy="provider_order",
            score_semantics=str(self.capabilities.score_semantics), source_unit="document", raw_response=raw,
            usage=UsageObservation(api_calls=1 if mode == "live" else None),
            cost=CostObservation(
                amount=None, basis="unknown",
                note="PostgreSQL/pgvector hosting billing is deployment-dependent; not estimated.",
                pricing_source="https://github.com/pgvector/pgvector",
            ),
            diagnostics={"execution_mode": mode, "table": self.table, "requested_top": top,
                         "query_embedding_dimensions": self.embedder.dimensions,
                         "returned_hits": len(hits), "provider_order_preserved": True,
                         "metadata_filters_applied": False},
        )

    def _normalize(self, raw: dict[str, Any], *, query_id: str, limit: int) -> list[RetrievedHit]:
        values = raw.get("rows")
        if not isinstance(values, list):
            raise ProviderError("Malformed pgvector response: rows must be an array.", code="MALFORMED_PROVIDER_RESPONSE")
        resolver = self.resolver or DocumentResolver([])
        hits: list[RetrievedHit] = []
        for position, row in enumerate(values[:limit], start=1):
            if isinstance(row, dict):
                raw_id, title, content, url, distance_value = (
                    row.get("id"), row.get("title"), row.get("content"), row.get("url"), row.get("distance")
                )
            elif isinstance(row, (list, tuple)) and len(row) == 5:
                raw_id, title, content, url, distance_value = row
            else:
                raise ProviderError("Malformed pgvector row: expected five columns.", code="MALFORMED_PROVIDER_RESPONSE")
            if not isinstance(raw_id, str) or not raw_id.strip():
                raise ProviderError("Malformed pgvector row: missing string id.", code="MALFORMED_PROVIDER_RESPONSE")
            url = url if isinstance(url, str) and url.strip() else None
            resolution = resolver.resolve(candidates=[url, raw_id])
            distance = (
                float(distance_value)
                if isinstance(distance_value, (int, float)) and not isinstance(distance_value, bool)
                and math.isfinite(float(distance_value)) else None
            )
            score = 1.0 - distance if distance is not None else None
            hits.append(RetrievedHit(
                rank=position, document_id=resolution.document_id if resolution else None,
                title=clean_display_text(title, limit=500).strip(),
                text=clean_display_text(content, limit=20_000).strip(),
                source_url=url, score=score, score_kind="provider_score" if score is not None else "none",
                metadata={"distance": distance, "resolve_method": resolution.method if resolution else None},
                native_ids={"id": raw_id},
            ))
        return hits

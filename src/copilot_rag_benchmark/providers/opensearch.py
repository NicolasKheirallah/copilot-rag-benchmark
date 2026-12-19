"""OpenSearch/Elasticsearch-style REST search adapter (fixture and live transport paths)."""

from __future__ import annotations

import math
import os
import re
from typing import Any
from urllib.parse import quote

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
from .custom_rest import validate_public_https_endpoint
from .http import HttpTransport, UrllibTransport
from .microsoft_common import clean_display_text, map_http_error
from .resolver import DocumentResolver

_INDEX_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,199}$")
_FIELD_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_ENV_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")


def opensearch_capabilities(*, provider_id: str, execution_mode: str = "live") -> ProviderCapabilities:
    return ProviderCapabilities(
        provider_id=provider_id,
        display_name="OpenSearch-compatible REST" + (" (fixture)" if execution_mode == "fixture" else ""),
        family="custom-rag",
        description=(
            "Minimal OpenSearch/Elasticsearch-compatible _search adapter for BM25 multi_match queries. "
            "Returned provider order/score semantics are external and not cross-provider comparable."
        ),
        document_retrieval=True, metadata_filters=False, pagination=False, relevance_scores=True,
        score_semantics="provider_defined: OpenSearch/Elasticsearch _score, analyzer/index dependent",
        citations=False, permission_trimming="unverified", cost_metadata=False, freshness_metadata=False,
        max_top_k=10000, result_unit="document", ranking_policy="provider_order",
        auth_requirements="Bearer-token value in an explicitly named environment variable.",
        licensing="Self-managed or managed OpenSearch/Elasticsearch licensing and service costs apply.",
        maturity="unverified", live_verified=False,
        notes=[
            "Fixture responses validate payload normalization only; no live cluster verified.",
            "Metadata filters and pagination are not mapped; filtered requests fail closed.",
            "Only _search multi_match is supported; special query syntax is sent as plain query text.",
        ],
    )


class OpenSearchProvider(Provider):
    def __init__(
        self,
        config: ProviderConfig,
        capabilities: ProviderCapabilities,
        *,
        resolver: DocumentResolver | None = None,
        transport: HttpTransport | None = None,
        fixture_responses: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(config, capabilities)
        self.resolver = resolver
        self.transport = transport or UrllibTransport()
        self.fixture_responses = fixture_responses
        settings = config.settings
        self.endpoint = str(settings.get("endpoint", "")).strip().rstrip("/")
        self.index = str(settings.get("index", "")).strip()
        if not self.index and config.execution_mode == "fixture":
            self.index = "fixture-index"
        self.query_fields = settings.get("query_fields", ["title", "content"])
        self.id_field = str(settings.get("id_field", "_id")).strip()
        self.title_field = str(settings.get("title_field", "title")).strip()
        self.content_field = str(settings.get("content_field", "content")).strip()
        self.url_field = str(settings.get("url_field", "url")).strip()
        self.auth_env = str(settings.get("auth_env", "COPILOT_RAG_OPENSEARCH_KEY")).strip()
        if not _INDEX_RE.fullmatch(self.index):
            raise ProviderInputError("OpenSearch adapter requires lowercase settings.index.")
        if not isinstance(self.query_fields, list) or not self.query_fields or any(
            not isinstance(field, str) or not _FIELD_RE.fullmatch(field) for field in self.query_fields
        ):
            raise ProviderInputError("query_fields must be a non-empty list of safe field names.")
        for label, value in (("id_field", self.id_field), ("title_field", self.title_field),
                             ("content_field", self.content_field), ("url_field", self.url_field)):
            if not _FIELD_RE.fullmatch(value):
                raise ProviderInputError(f"{label} must be a safe source field name.")
        if not _ENV_RE.fullmatch(self.auth_env):
            raise ProviderInputError("auth_env must be an environment variable name.")
        if config.execution_mode == "live":
            validate_public_https_endpoint(self.endpoint)
        elif not self.endpoint:
            self.endpoint = "https://fixture.invalid"

    def execute(self, query: Query, *, limit: int, timeout_seconds: float) -> RetrievalResponse:
        top = min(limit, 10000)
        body = {
            "size": top,
            "query": {"multi_match": {"query": query.text, "fields": list(self.query_fields), "type": "best_fields"}},
        }
        mode = "live"
        if self.fixture_responses is not None:
            mode = "fixture"
            if query.id not in self.fixture_responses:
                raise ProviderError(f"Fixture response is missing for query '{query.id}'.", code="FIXTURE_MISSING")
            raw = self.fixture_responses[query.id]
            if not isinstance(raw, dict):
                raise ProviderError("Fixture response must be a JSON object.", code="FIXTURE_INVALID")
        else:
            api_key = os.environ.get(self.auth_env, "").strip()
            if not api_key:
                raise ProviderError(
                    f"No OpenSearch bearer token found in environment variable {self.auth_env}.",
                    code="PROVIDER_AUTH_REQUIRED",
                )
            url = f"{self.endpoint}/{quote(self.index, safe='')}/_search"
            response = self.transport.request(
                "POST", url,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "Accept": "application/json"},
                json_body=body, timeout=timeout_seconds,
            )
            if not 200 <= response.status < 300:
                raise map_http_error(response, provider="OpenSearch")
            raw = response.json()
        hits = self._normalize(raw, query_id=query.id, limit=limit)
        return RetrievalResponse(
            provider_id=self.config.id, query_id=query.id, hits=hits, ranking_policy="provider_order",
            score_semantics=str(self.capabilities.score_semantics), source_unit="document", raw_response=raw,
            usage=UsageObservation(api_calls=1 if mode == "live" else None),
            cost=CostObservation(
                amount=None, basis="unknown",
                note="Managed cluster/cloud billing depends on deployment and query features; not estimated.",
                pricing_source="https://opensearch.org/docs/latest/",
            ),
            diagnostics={"execution_mode": mode, "index": self.index, "requested_top": top,
                         "returned_hits": len(hits), "provider_order_preserved": True,
                         "metadata_filters_applied": False},
        )

    def _normalize(self, raw: dict[str, Any], *, query_id: str, limit: int) -> list[RetrievedHit]:
        outer = raw.get("hits")
        values = outer.get("hits") if isinstance(outer, dict) else None
        if not isinstance(values, list):
            raise ProviderError(
                "Malformed OpenSearch response: hits.hits must be an array.", code="MALFORMED_PROVIDER_RESPONSE"
            )
        resolver = self.resolver or DocumentResolver([])
        hits: list[RetrievedHit] = []
        for position, item in enumerate(values[:limit], start=1):
            if not isinstance(item, dict) or not isinstance(item.get("_source"), dict):
                raise ProviderError(
                    "Malformed OpenSearch hit: expected object with _source.", code="MALFORMED_PROVIDER_RESPONSE"
                )
            source = item["_source"]
            raw_id = item.get("_id")
            if not isinstance(raw_id, str) or not raw_id.strip():
                raise ProviderError(
                    "Malformed OpenSearch hit: missing _id.", code="MALFORMED_PROVIDER_RESPONSE"
                )
            url = source.get(self.url_field) if self.url_field != "_id" else None
            url = url if isinstance(url, str) and url.strip() else None
            resolution = resolver.resolve(candidates=[url, raw_id])
            score_value = item.get("_score")
            score = (
                float(score_value)
                if isinstance(score_value, (int, float)) and not isinstance(score_value, bool)
                and math.isfinite(float(score_value)) else None
            )
            hits.append(RetrievedHit(
                rank=position, document_id=resolution.document_id if resolution else None,
                title=clean_display_text(source.get(self.title_field), limit=500).strip(),
                text=clean_display_text(source.get(self.content_field), limit=20_000).strip(),
                source_url=url, score=score, score_kind="provider_score" if score is not None else "none",
                metadata={"_index": item.get("_index"), "_score": score,
                          "resolve_method": resolution.method if resolution else None},
                native_ids={self.id_field: raw_id},
            ))
        return hits

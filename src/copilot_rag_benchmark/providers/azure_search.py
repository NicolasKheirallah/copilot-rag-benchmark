"""Azure AI Search REST retrieval adapter (fixture and live transport paths)."""

from __future__ import annotations

import math
import os
import re
from typing import Any
from urllib.parse import quote, urlsplit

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
from .http import HttpTransport, UrllibTransport
from .microsoft_common import clean_display_text, map_http_error
from .resolver import DocumentResolver

AZURE_SEARCH_DOCS_URL = "https://learn.microsoft.com/azure/search/search-query-rest-api"
_INDEX_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$")
_FIELD_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_ENV_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_VERSION_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:-preview)?$")
_QUERY_TYPES = {"simple", "full", "semantic"}
_DEFAULT_ENDPOINT = ""


def azure_search_capabilities(*, provider_id: str, execution_mode: str = "live") -> ProviderCapabilities:
    fixture = execution_mode == "fixture"
    return ProviderCapabilities(
        provider_id=provider_id,
        display_name="Azure AI Search" + (" (fixture)" if fixture else ""),
        family="custom-rag",
        description=(
            "Generic Azure AI Search REST adapter with configurable index/field mapping. "
            "Scores come from the configured Azure index and are not comparable across providers or indexes."
        ),
        document_retrieval=True,
        metadata_filters=False,
        pagination=False,
        relevance_scores=True,
        score_semantics="provider_defined: Azure BM25/semantic/vector score, index-configuration dependent",
        citations=False,
        permission_trimming="unverified",
        cost_metadata=False,
        freshness_metadata=False,
        max_top_k=1000,
        result_unit="document",
        ranking_policy="provider_order",
        auth_requirements="Azure AI Search query API key in an explicitly named environment variable.",
        licensing="Customer Azure AI Search service charges apply; verify pricing and index configuration.",
        maturity="unverified",
        live_verified=False,
        notes=[
            "Fixture responses validate payload normalization only; no live Azure tenant or index was verified.",
            "Metadata filters and cursor pagination are not implemented and fail closed when requested.",
            "Returned order is preserved; scores are optional diagnostics and never cross-provider comparable.",
        ],
    )


class AzureSearchProvider(Provider):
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
        self.index_name = str(settings.get("index_name", "")).strip()
        self.api_version = str(settings.get("api_version", "2023-11-01")).strip()
        self.query_type = str(settings.get("query_type", "simple")).strip().lower()
        self.api_key_env = str(settings.get("api_key_env", "COPILOT_RAG_AZURE_SEARCH_KEY")).strip()
        self.id_field = str(settings.get("id_field", "id")).strip()
        self.title_field = str(settings.get("title_field", "title")).strip()
        self.content_field = str(settings.get("content_field", "content")).strip()
        self.url_field = str(settings.get("url_field", "url")).strip()
        if not _INDEX_RE.fullmatch(self.index_name):
            raise ProviderInputError(
                "Azure AI Search adapter requires settings.index_name (letters, digits, '_' or '-')."
            )
        if not _VERSION_RE.fullmatch(self.api_version):
            raise ProviderInputError("api_version must look like YYYY-MM-DD or YYYY-MM-DD-preview.")
        if self.query_type not in _QUERY_TYPES:
            raise ProviderInputError("query_type must be simple, full or semantic.")
        if not _ENV_RE.fullmatch(self.api_key_env):
            raise ProviderInputError("api_key_env must be an environment variable name.")
        for label, value in (
            ("id_field", self.id_field),
            ("title_field", self.title_field),
            ("content_field", self.content_field),
            ("url_field", self.url_field),
        ):
            if not _FIELD_RE.fullmatch(value):
                raise ProviderInputError(f"{label} must be a safe Azure field name.")
        if config.execution_mode == "live":
            self._validate_endpoint()
        elif not self.endpoint:
            # Fixture mode may omit a network endpoint; never used to send.
            self.endpoint = "https://fixture.invalid"

    def _validate_endpoint(self) -> None:
        parsed = urlsplit(self.endpoint)
        host = (parsed.hostname or "").lower()
        if (
            parsed.scheme != "https"
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or parsed.path not in {"", "/"}
            or not host.endswith(".search.windows.net")
            or host == ".search.windows.net"
        ):
            raise ProviderInputError(
                "Azure AI Search live endpoint must be an https://<service>.search.windows.net origin with no credentials, path, query or fragment."
            )

    def execute(self, query: Query, *, limit: int, timeout_seconds: float) -> RetrievalResponse:
        top = min(limit, 50 if self.query_type == "semantic" else 1000)
        body: dict[str, Any] = {
            "search": query.text,
            "top": top,
            "queryType": self.query_type,
            "count": False,
        }
        mode = "live"
        if self.fixture_responses is not None:
            mode = "fixture"
            if query.id not in self.fixture_responses:
                raise ProviderError(
                    f"Fixture response is missing for query '{query.id}'.", code="FIXTURE_MISSING"
                )
            raw = self.fixture_responses[query.id]
            if not isinstance(raw, dict):
                raise ProviderError("Fixture response must be a JSON object.", code="FIXTURE_INVALID")
        else:
            api_key = os.environ.get(self.api_key_env, "").strip()
            if not api_key:
                raise ProviderError(
                    f"No Azure AI Search API key found in environment variable {self.api_key_env}. "
                    "Configure a query key; key values are never logged or included in errors.",
                    code="PROVIDER_AUTH_REQUIRED",
                )
            url = (
                f"{self.endpoint}/indexes/{quote(self.index_name, safe='')}/docs/search"
                f"?api-version={quote(self.api_version, safe='')}"
            )
            response = self.transport.request(
                "POST",
                url,
                headers={
                    "api-key": api_key,
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json_body=body,
                timeout=timeout_seconds,
            )
            if not 200 <= response.status < 300:
                raise map_http_error(response, provider="Azure AI Search")
            raw = response.json()
        hits = self._normalize(raw, query_id=query.id, limit=limit)
        return RetrievalResponse(
            provider_id=self.config.id,
            query_id=query.id,
            hits=hits,
            ranking_policy="provider_order",
            score_semantics=str(self.capabilities.score_semantics),
            source_unit="document",
            raw_response=raw,
            usage=UsageObservation(api_calls=1 if mode == "live" else None),
            cost=CostObservation(
                amount=None,
                basis="unknown",
                note="Azure AI Search billing depends on service tier, replicas/partitions, features and query volume; not estimated here.",
                pricing_source=AZURE_SEARCH_DOCS_URL,
            ),
            diagnostics={
                "execution_mode": mode,
                "index_name": self.index_name,
                "query_type": self.query_type,
                "requested_top": top,
                "returned_hits": len(hits),
                "provider_order_preserved": True,
                "metadata_filters_applied": False,
            },
        )

    def _normalize(self, raw: dict[str, Any], *, query_id: str, limit: int) -> list[RetrievedHit]:
        values = raw.get("value")
        if not isinstance(values, list):
            raise ProviderError(
                "Malformed Azure AI Search response: value must be an array.",
                code="MALFORMED_PROVIDER_RESPONSE",
            )
        resolver = self.resolver or DocumentResolver([])
        hits: list[RetrievedHit] = []
        for position, item in enumerate(values[:limit], start=1):
            if not isinstance(item, dict):
                raise ProviderError(
                    "Malformed Azure AI Search response: result item must be an object.",
                    code="MALFORMED_PROVIDER_RESPONSE",
                )
            raw_id = item.get(self.id_field)
            if not isinstance(raw_id, str) or not raw_id.strip():
                raise ProviderError(
                    f"Malformed Azure AI Search response: missing/non-string id field '{self.id_field}'.",
                    code="MALFORMED_PROVIDER_RESPONSE",
                )
            url = item.get(self.url_field)
            url = url if isinstance(url, str) and url.strip() else None
            resolution = resolver.resolve(candidates=[url, raw_id])
            score_value = item.get("@search.score")
            score = (
                float(score_value)
                if isinstance(score_value, (int, float))
                and not isinstance(score_value, bool)
                and math.isfinite(float(score_value))
                else None
            )
            hits.append(
                RetrievedHit(
                    rank=position,
                    document_id=resolution.document_id if resolution else None,
                    title=clean_display_text(item.get(self.title_field), limit=500).strip(),
                    text=clean_display_text(item.get(self.content_field), limit=20_000).strip(),
                    source_url=url,
                    score=score,
                    score_kind="provider_score" if score is not None else "none",
                    metadata={
                        "@search.score": score,
                        "@search.reranker_score": item.get("@search.reranker_score")
                        if isinstance(item.get("@search.reranker_score"), (int, float))
                        and not isinstance(item.get("@search.reranker_score"), bool)
                        and math.isfinite(float(item.get("@search.reranker_score")))
                        else None,
                        "resolve_method": resolution.method if resolution else None,
                    },
                    native_ids={self.id_field: raw_id},
                )
            )
        return hits

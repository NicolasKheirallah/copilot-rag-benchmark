"""Minimal Chroma v2 REST query adapter using deterministic local hashing query embeddings."""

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
from .local_rag import HashingEmbedder
from .microsoft_common import clean_display_text, map_http_error
from .resolver import DocumentResolver

_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_FIELD_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_ENV_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")


def chroma_capabilities(*, provider_id: str, execution_mode: str = "live") -> ProviderCapabilities:
    return ProviderCapabilities(
        provider_id=provider_id,
        display_name="Chroma REST" + (" (fixture)" if execution_mode == "fixture" else ""),
        family="custom-rag",
        description=(
            "Minimal Chroma v2 REST collection query adapter. Queries use deterministic local hashing "
            "embeddings and map returned documents/metadatas/distances. Scores map 1-distance and "
            "are provider-defined, not cross-provider comparable."
        ),
        document_retrieval=True, metadata_filters=False, pagination=False, relevance_scores=True,
        score_semantics="provider_defined: 1 - Chroma query distance (collection embedding dependent)",
        citations=False, permission_trimming="unverified", cost_metadata=False, freshness_metadata=False,
        max_top_k=1000, result_unit="document", ranking_policy="provider_order",
        auth_requirements="Chroma bearer-token value in an explicitly named environment variable.",
        licensing="Chroma self-managed or managed service terms and costs apply.",
        maturity="unverified", live_verified=False,
        notes=[
            "Fixture responses validate payload normalization only; no live Chroma server verified.",
            "Collection is resolved by name then queried by returned id in live mode.",
            "No where-filter mapping or pagination; query embeddings must match collection dimensions.",
        ],
    )


class ChromaProvider(Provider):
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
        self.tenant = str(settings.get("tenant", "default_tenant")).strip()
        self.database = str(settings.get("database", "default_database")).strip()
        self.collection = str(settings.get("collection", "")).strip()
        if not self.collection and config.execution_mode == "fixture":
            self.collection = "fixture-collection"
        dimensions = settings.get("embedding_dimensions", 512)
        if isinstance(dimensions, bool) or not isinstance(dimensions, int) or not 32 <= dimensions <= 8192:
            raise ProviderInputError("embedding_dimensions must be an integer from 32 to 8192.")
        self.embedder = HashingEmbedder(dimensions)
        self.title_field = str(settings.get("title_field", "title")).strip()
        self.url_field = str(settings.get("url_field", "url")).strip()
        self.auth_env = str(settings.get("auth_env", "COPILOT_RAG_CHROMA_KEY")).strip()
        for label, value in (("tenant", self.tenant), ("database", self.database), ("collection", self.collection)):
            if not _NAME_RE.fullmatch(value):
                raise ProviderInputError(f"Chroma adapter {label} must be a safe identifier.")
        for label, value in (("title_field", self.title_field), ("url_field", self.url_field)):
            if not _FIELD_RE.fullmatch(value):
                raise ProviderInputError(f"{label} must be a safe metadata field name.")
        if not _ENV_RE.fullmatch(self.auth_env):
            raise ProviderInputError("auth_env must be an environment variable name.")
        if config.execution_mode == "live":
            validate_public_https_endpoint(self.endpoint)
        elif not self.endpoint:
            self.endpoint = "https://fixture.invalid"

    def _base(self) -> str:
        return (
            f"{self.endpoint}/api/v2/tenants/{quote(self.tenant, safe='')}"
            f"/databases/{quote(self.database, safe='')}/collections"
        )

    def execute(self, query: Query, *, limit: int, timeout_seconds: float) -> RetrievalResponse:
        top = min(limit, 1000)
        vector = self.embedder.encode([query.text])[0]
        body = {"query_embeddings": [vector], "n_results": top, "include": ["documents", "metadatas", "distances"]}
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
                    f"No Chroma token found in environment variable {self.auth_env}.",
                    code="PROVIDER_AUTH_REQUIRED",
                )
            headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
            collection_url = f"{self._base()}/{quote(self.collection, safe='')}"
            lookup = self.transport.request(
                "GET", collection_url, headers=headers, timeout=timeout_seconds
            )
            if not 200 <= lookup.status < 300:
                raise map_http_error(lookup, provider="Chroma")
            collection_raw = lookup.json()
            collection_id = collection_raw.get("id") if isinstance(collection_raw, dict) else None
            if not isinstance(collection_id, str) or not collection_id.strip():
                raise ProviderError(
                    "Malformed Chroma collection lookup: missing id.", code="MALFORMED_PROVIDER_RESPONSE"
                )
            query_url = f"{self._base()}/{quote(collection_id, safe='')}/query"
            response = self.transport.request(
                "POST", query_url, headers={**headers, "Content-Type": "application/json"},
                json_body=body, timeout=timeout_seconds,
            )
            if not 200 <= response.status < 300:
                raise map_http_error(response, provider="Chroma")
            raw = response.json()
        hits = self._normalize(raw, query_id=query.id, limit=limit)
        return RetrievalResponse(
            provider_id=self.config.id, query_id=query.id, hits=hits, ranking_policy="provider_order",
            score_semantics=str(self.capabilities.score_semantics), source_unit="document", raw_response=raw,
            usage=UsageObservation(api_calls=1 if mode == "live" else None),
            cost=CostObservation(
                amount=None, basis="unknown",
                note="Chroma self-managed/managed billing depends on deployment; not estimated here.",
                pricing_source="https://docs.trychroma.com/",
            ),
            diagnostics={"execution_mode": mode, "tenant": self.tenant, "database": self.database,
                         "collection": self.collection, "requested_top": top,
                         "query_embedding_dimensions": self.embedder.dimensions,
                         "returned_hits": len(hits), "provider_order_preserved": True,
                         "metadata_filters_applied": False},
        )

    @staticmethod
    def _column(raw: dict[str, Any], key: str) -> list[Any]:
        value = raw.get(key)
        if not isinstance(value, list) or not value or not isinstance(value[0], list):
            raise ProviderError(
                f"Malformed Chroma response: {key} must be an array containing one result list.",
                code="MALFORMED_PROVIDER_RESPONSE",
            )
        return value[0]

    def _normalize(self, raw: dict[str, Any], *, query_id: str, limit: int) -> list[RetrievedHit]:
        ids = self._column(raw, "ids")
        documents = self._column(raw, "documents")
        metadatas = self._column(raw, "metadatas")
        distances = self._column(raw, "distances")
        if not (len(ids) == len(documents) == len(metadatas) == len(distances)):
            raise ProviderError(
                "Malformed Chroma response: ids/documents/metadatas/distances lengths differ.",
                code="MALFORMED_PROVIDER_RESPONSE",
            )
        resolver = self.resolver or DocumentResolver([])
        hits: list[RetrievedHit] = []
        for position, (raw_id, document, metadata, distance_value) in enumerate(
            zip(ids[:limit], documents[:limit], metadatas[:limit], distances[:limit], strict=True), start=1
        ):
            if not isinstance(raw_id, str) or not raw_id.strip() or not isinstance(metadata, dict):
                raise ProviderError(
                    "Malformed Chroma hit: expected string id and metadata object.",
                    code="MALFORMED_PROVIDER_RESPONSE",
                )
            url = metadata.get(self.url_field)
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
                title=clean_display_text(metadata.get(self.title_field), limit=500).strip(),
                text=clean_display_text(document, limit=20_000).strip(),
                source_url=url, score=score, score_kind="provider_score" if score is not None else "none",
                metadata={"distance": distance, "resolve_method": resolution.method if resolution else None},
                native_ids={"id": raw_id},
            ))
        return hits

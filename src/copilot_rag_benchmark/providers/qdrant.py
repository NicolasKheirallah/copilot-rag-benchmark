"""Qdrant REST vector-search adapter using the local deterministic hashing query embedder."""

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

_COLLECTION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,199}$")
_FIELD_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]{0,127}$")
_ENV_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")


def qdrant_capabilities(*, provider_id: str, execution_mode: str = "live") -> ProviderCapabilities:
    return ProviderCapabilities(
        provider_id=provider_id,
        display_name="Qdrant REST" + (" (fixture)" if execution_mode == "fixture" else ""),
        family="custom-rag",
        description=(
            "Qdrant points/query REST adapter with payload field mapping. Queries are embedded by "
            "the deterministic local hashing baseline; only collections indexed with matching "
            "vectors are meaningful. Scores are provider-defined, not cross-provider comparable."
        ),
        document_retrieval=True, metadata_filters=False, pagination=False, relevance_scores=True,
        score_semantics="provider_defined: Qdrant similarity score for the configured local hashing query vector",
        citations=False, permission_trimming="unverified", cost_metadata=False, freshness_metadata=False,
        max_top_k=1000, result_unit="document", ranking_policy="provider_order",
        auth_requirements="Qdrant bearer-token value in an explicitly named environment variable.",
        licensing="Qdrant self-managed or managed service terms and costs apply.",
        maturity="unverified", live_verified=False,
        notes=[
            "Fixture responses validate payload normalization only; no live Qdrant server verified.",
            "No metadata filter mapping; filtered requests fail closed.",
            "Query vectors use deterministic hashing baseline dimensions; stored collection vectors must match.",
        ],
    )


class QdrantProvider(Provider):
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
        self.collection = str(settings.get("collection", "")).strip()
        if not self.collection and config.execution_mode == "fixture":
            self.collection = "fixture-collection"
        dimensions = settings.get("embedding_dimensions", 512)
        if isinstance(dimensions, bool) or not isinstance(dimensions, int) or not 32 <= dimensions <= 8192:
            raise ProviderInputError("embedding_dimensions must be an integer from 32 to 8192.")
        self.embedder = HashingEmbedder(dimensions)
        self.id_field = str(settings.get("id_field", "id")).strip()
        self.title_field = str(settings.get("title_field", "title")).strip()
        self.content_field = str(settings.get("content_field", "content")).strip()
        self.url_field = str(settings.get("url_field", "url")).strip()
        self.auth_env = str(settings.get("auth_env", "COPILOT_RAG_QDRANT_KEY")).strip()
        if not _COLLECTION_RE.fullmatch(self.collection):
            raise ProviderInputError("Qdrant adapter requires settings.collection (letters, digits, '.', '_' or '-').")
        for label, value in (("id_field", self.id_field), ("title_field", self.title_field),
                             ("content_field", self.content_field), ("url_field", self.url_field)):
            if not _FIELD_RE.fullmatch(value):
                raise ProviderInputError(f"{label} must be a safe payload field path.")
        if not _ENV_RE.fullmatch(self.auth_env):
            raise ProviderInputError("auth_env must be an environment variable name.")
        if config.execution_mode == "live":
            validate_public_https_endpoint(self.endpoint)
        elif not self.endpoint:
            self.endpoint = "https://fixture.invalid"

    @staticmethod
    def _payload_value(payload: dict[str, Any], dotted: str) -> Any:
        value: Any = payload
        for part in dotted.split("."):
            if not isinstance(value, dict):
                return None
            value = value.get(part)
        return value

    def execute(self, query: Query, *, limit: int, timeout_seconds: float) -> RetrievalResponse:
        top = min(limit, 1000)
        vector = self.embedder.encode([query.text])[0]
        body = {"query": vector, "limit": top, "with_payload": True, "with_vector": False}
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
                    f"No Qdrant token found in environment variable {self.auth_env}.", code="PROVIDER_AUTH_REQUIRED"
                )
            url = f"{self.endpoint}/collections/{quote(self.collection, safe='')}/points/query"
            response = self.transport.request(
                "POST", url,
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "Accept": "application/json"},
                json_body=body, timeout=timeout_seconds,
            )
            if not 200 <= response.status < 300:
                raise map_http_error(response, provider="Qdrant")
            raw = response.json()
        hits = self._normalize(raw, query_id=query.id, limit=limit)
        return RetrievalResponse(
            provider_id=self.config.id, query_id=query.id, hits=hits, ranking_policy="provider_order",
            score_semantics=str(self.capabilities.score_semantics), source_unit="document", raw_response=raw,
            usage=UsageObservation(api_calls=1 if mode == "live" else None),
            cost=CostObservation(
                amount=None, basis="unknown",
                note="Qdrant self-managed/managed billing depends on deployment; not estimated here.",
                pricing_source="https://qdrant.tech/documentation/",
            ),
            diagnostics={"execution_mode": mode, "collection": self.collection, "requested_top": top,
                         "query_embedding_dimensions": self.embedder.dimensions,
                         "returned_hits": len(hits), "provider_order_preserved": True,
                         "metadata_filters_applied": False},
        )

    def _normalize(self, raw: dict[str, Any], *, query_id: str, limit: int) -> list[RetrievedHit]:
        result = raw.get("result")
        values = result.get("points") if isinstance(result, dict) else None
        if not isinstance(values, list):
            raise ProviderError(
                "Malformed Qdrant response: result.points must be an array.", code="MALFORMED_PROVIDER_RESPONSE"
            )
        resolver = self.resolver or DocumentResolver([])
        hits: list[RetrievedHit] = []
        for position, item in enumerate(values[:limit], start=1):
            if not isinstance(item, dict) or not isinstance(item.get("payload"), dict):
                raise ProviderError(
                    "Malformed Qdrant hit: expected object with payload.", code="MALFORMED_PROVIDER_RESPONSE"
                )
            raw_id = item.get(self.id_field)
            if isinstance(raw_id, (int, float)) and not isinstance(raw_id, bool):
                raw_id = str(raw_id)
            if not isinstance(raw_id, str) or not raw_id.strip():
                raise ProviderError(
                    f"Malformed Qdrant hit: missing id field '{self.id_field}'.", code="MALFORMED_PROVIDER_RESPONSE"
                )
            payload = item["payload"]
            url = self._payload_value(payload, self.url_field)
            url = url if isinstance(url, str) and url.strip() else None
            resolution = resolver.resolve(candidates=[url, raw_id])
            score_value = item.get("score")
            score = (
                float(score_value)
                if isinstance(score_value, (int, float)) and not isinstance(score_value, bool)
                and math.isfinite(float(score_value)) else None
            )
            hits.append(RetrievedHit(
                rank=position, document_id=resolution.document_id if resolution else None,
                title=clean_display_text(self._payload_value(payload, self.title_field), limit=500).strip(),
                text=clean_display_text(self._payload_value(payload, self.content_field), limit=20_000).strip(),
                source_url=url, score=score, score_kind="provider_score" if score is not None else "none",
                metadata={"score": score, "resolve_method": resolution.method if resolution else None},
                native_ids={self.id_field: raw_id},
            ))
        return hits

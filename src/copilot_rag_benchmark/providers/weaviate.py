"""Weaviate GraphQL vector-search adapter using deterministic local hashing query embeddings."""

from __future__ import annotations

import json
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
from .custom_rest import validate_public_https_endpoint
from .http import HttpTransport, UrllibTransport
from .local_rag import HashingEmbedder
from .microsoft_common import clean_display_text, map_http_error
from .resolver import DocumentResolver

_CLASS_RE = re.compile(r"^[A-Z][A-Za-z0-9_]{0,63}$")
_FIELD_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_ENV_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")


def weaviate_capabilities(*, provider_id: str, execution_mode: str = "live") -> ProviderCapabilities:
    return ProviderCapabilities(
        provider_id=provider_id,
        display_name="Weaviate GraphQL" + (" (fixture)" if execution_mode == "fixture" else ""),
        family="custom-rag",
        description=(
            "Minimal Weaviate GraphQL nearVector adapter. Queries use the deterministic local hashing "
            "query embedding; only classes indexed with matching vectors are meaningful. Scores map "
            "1 - distance and remain provider-defined, not cross-provider comparable."
        ),
        document_retrieval=True, metadata_filters=False, pagination=False, relevance_scores=True,
        score_semantics="provider_defined: 1 - Weaviate nearVector distance (vector-index dependent)",
        citations=False, permission_trimming="unverified", cost_metadata=False, freshness_metadata=False,
        max_top_k=1000, result_unit="document", ranking_policy="provider_order",
        auth_requirements="Weaviate bearer-token value in an explicitly named environment variable.",
        licensing="Weaviate self-managed or managed service terms and costs apply.",
        maturity="unverified", live_verified=False,
        notes=[
            "Fixture responses validate GraphQL payload normalization only; no live Weaviate verified.",
            "No metadata filter mapping or pagination; filtered requests fail closed.",
            "Query vectors use deterministic hashing dimensions; class vectors must match dimensions.",
        ],
    )


class WeaviateProvider(Provider):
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
        self.class_name = str(settings.get("class_name", "")).strip()
        if not self.class_name and config.execution_mode == "fixture":
            self.class_name = "FixtureDocument"
        dimensions = settings.get("embedding_dimensions", 512)
        if isinstance(dimensions, bool) or not isinstance(dimensions, int) or not 32 <= dimensions <= 8192:
            raise ProviderInputError("embedding_dimensions must be an integer from 32 to 8192.")
        self.embedder = HashingEmbedder(dimensions)
        self.id_field = str(settings.get("id_field", "id")).strip()
        self.title_field = str(settings.get("title_field", "title")).strip()
        self.content_field = str(settings.get("content_field", "content")).strip()
        self.url_field = str(settings.get("url_field", "url")).strip()
        self.auth_env = str(settings.get("auth_env", "COPILOT_RAG_WEAVIATE_KEY")).strip()
        if not _CLASS_RE.fullmatch(self.class_name):
            raise ProviderInputError("Weaviate adapter requires settings.class_name (capitalized identifier).")
        for label, value in (("id_field", self.id_field), ("title_field", self.title_field),
                             ("content_field", self.content_field), ("url_field", self.url_field)):
            if not _FIELD_RE.fullmatch(value):
                raise ProviderInputError(f"{label} must be a safe class property name.")
        if not _ENV_RE.fullmatch(self.auth_env):
            raise ProviderInputError("auth_env must be an environment variable name.")
        if config.execution_mode == "live":
            validate_public_https_endpoint(self.endpoint)
        elif not self.endpoint:
            self.endpoint = "https://fixture.invalid"

    def _query_text(self, vector: list[float], top: int) -> str:
        fields = " ".join((self.id_field, self.title_field, self.content_field, self.url_field))
        vector_json = json.dumps(vector, separators=(",", ":"))
        return (
            "{Get{" + self.class_name + "(nearVector:{vector:" + vector_json + "},limit:" + str(top) + "){"
            + fields + " _additional{id distance}}}}"
        )

    def execute(self, query: Query, *, limit: int, timeout_seconds: float) -> RetrievalResponse:
        top = min(limit, 1000)
        vector = self.embedder.encode([query.text])[0]
        gql = self._query_text(vector, top)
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
                    f"No Weaviate token found in environment variable {self.auth_env}.",
                    code="PROVIDER_AUTH_REQUIRED",
                )
            response = self.transport.request(
                "POST", f"{self.endpoint}/v1/graphql",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "Accept": "application/json"},
                json_body={"query": gql}, timeout=timeout_seconds,
            )
            if not 200 <= response.status < 300:
                raise map_http_error(response, provider="Weaviate")
            raw = response.json()
        hits = self._normalize(raw, query_id=query.id, limit=limit)
        return RetrievalResponse(
            provider_id=self.config.id, query_id=query.id, hits=hits, ranking_policy="provider_order",
            score_semantics=str(self.capabilities.score_semantics), source_unit="document", raw_response=raw,
            usage=UsageObservation(api_calls=1 if mode == "live" else None),
            cost=CostObservation(
                amount=None, basis="unknown",
                note="Weaviate self-managed/managed billing depends on deployment; not estimated here.",
                pricing_source="https://weaviate.io/developers/weaviate",
            ),
            diagnostics={"execution_mode": mode, "class_name": self.class_name, "requested_top": top,
                         "query_embedding_dimensions": self.embedder.dimensions,
                         "returned_hits": len(hits), "provider_order_preserved": True,
                         "metadata_filters_applied": False},
        )

    def _normalize(self, raw: dict[str, Any], *, query_id: str, limit: int) -> list[RetrievedHit]:
        data = raw.get("data")
        values = data.get("Get", {}).get(self.class_name) if isinstance(data, dict) and isinstance(data.get("Get"), dict) else None
        if isinstance(raw.get("errors"), list) and raw["errors"]:
            raise ProviderError(
                "Weaviate GraphQL returned errors.", code="MALFORMED_PROVIDER_RESPONSE"
            )
        if not isinstance(values, list):
            raise ProviderError(
                "Malformed Weaviate response: data.Get.<class> must be an array.",
                code="MALFORMED_PROVIDER_RESPONSE",
            )
        resolver = self.resolver or DocumentResolver([])
        hits: list[RetrievedHit] = []
        for position, item in enumerate(values[:limit], start=1):
            if not isinstance(item, dict) or not isinstance(item.get("_additional"), dict):
                raise ProviderError(
                    "Malformed Weaviate object: expected properties with _additional.",
                    code="MALFORMED_PROVIDER_RESPONSE",
                )
            additional = item["_additional"]
            raw_id = item.get(self.id_field) if self.id_field != "id" else None
            if not isinstance(raw_id, str) or not raw_id.strip():
                raw_id = additional.get("id")
            if not isinstance(raw_id, str) or not raw_id.strip():
                raise ProviderError(
                    "Malformed Weaviate object: missing _additional.id.",
                    code="MALFORMED_PROVIDER_RESPONSE",
                )
            url = item.get(self.url_field)
            url = url if isinstance(url, str) and url.strip() else None
            resolution = resolver.resolve(candidates=[url, raw_id])
            distance_value = additional.get("distance")
            distance = (
                float(distance_value)
                if isinstance(distance_value, (int, float)) and not isinstance(distance_value, bool)
                and math.isfinite(float(distance_value)) else None
            )
            score = 1.0 - distance if distance is not None else None
            hits.append(RetrievedHit(
                rank=position, document_id=resolution.document_id if resolution else None,
                title=clean_display_text(item.get(self.title_field), limit=500).strip(),
                text=clean_display_text(item.get(self.content_field), limit=20_000).strip(),
                source_url=url, score=score, score_kind="provider_score" if score is not None else "none",
                metadata={"distance": distance, "resolve_method": resolution.method if resolution else None},
                native_ids={self.id_field: raw_id},
            ))
        return hits

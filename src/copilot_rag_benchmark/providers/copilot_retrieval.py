"""Microsoft 365 Copilot Retrieval API adapter.

Documented request/response behavior is implemented against the v1.0 endpoint.
No live-tenant call is made unless a token and live execution mode are supplied.
Results are documented as unordered, so the adapter derives document rank by
sorting each hit's best extract relevanceScore descending. That decision is
recorded in every response and must be disclosed in comparisons.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import urlsplit

from ..errors import ProviderAuthError, ProviderError, ProviderInputError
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
from .filters import build_copilot_filter
from .http import HttpTransport, UrllibTransport
from .microsoft_common import clean_display_text, map_http_error, resolve_token
from .resolver import DocumentResolver

COPILOT_RETRIEVAL_ENDPOINT = "https://graph.microsoft.com/v1.0/copilot/retrieval"
COPILOT_RETRIEVAL_DOCS_URL = (
    "https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api/ai-services/retrieval/overview"
)
DEFAULT_TOKEN_ENV = "COPILOT_RAG_GRAPH_TOKEN"
DATA_SOURCES = ("sharePoint", "oneDriveBusiness", "externalItem")


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _best_extract(extracts: Any) -> tuple[str, float | None, list[dict[str, Any]]]:
    if extracts is None:
        return "", None, []
    if not isinstance(extracts, list):
        raise ProviderError("Malformed Copilot Retrieval response: extracts must be an array.", code="MALFORMED_PROVIDER_RESPONSE")
    normalized: list[dict[str, Any]] = []
    scored: list[tuple[int, float, str]] = []
    for index, raw in enumerate(extracts):
        if not isinstance(raw, dict):
            raise ProviderError("Malformed Copilot Retrieval response: each extract must be an object.", code="MALFORMED_PROVIDER_RESPONSE")
        text = clean_display_text(raw.get("text"), limit=100_000)
        score = _number(raw.get("relevanceScore"))
        normalized.append(
            {
                "text": text,
                "relevanceScore": score,
                "pageNumbers": raw.get("pageNumbers") if isinstance(raw.get("pageNumbers"), list) else [],
            }
        )
        if score is not None:
            scored.append((index, score, text))
    if not scored:
        text = next((item["text"] for item in normalized if item["text"]), "")
        return text, None, normalized
    scored.sort(key=lambda item: (-item[1], item[0]))
    return scored[0][2], scored[0][1], normalized


def normalize_copilot_response(
    raw: dict[str, Any],
    *,
    provider_id: str,
    query_id: str,
    limit: int,
    resolver: DocumentResolver,
) -> list[RetrievedHit]:
    raw_hits = raw.get("retrievalHits")
    if raw_hits is None:
        raise ProviderError(
            "Malformed Copilot Retrieval response: retrievalHits is missing.", code="MALFORMED_PROVIDER_RESPONSE"
        )
    if not isinstance(raw_hits, list):
        raise ProviderError(
            "Malformed Copilot Retrieval response: retrievalHits must be an array.", code="MALFORMED_PROVIDER_RESPONSE"
        )
    provisional: list[tuple[int, float | None, dict[str, Any], str]] = []
    for index, raw_hit in enumerate(raw_hits):
        if not isinstance(raw_hit, dict):
            raise ProviderError("Malformed Copilot Retrieval response: each retrieval hit must be an object.", code="MALFORMED_PROVIDER_RESPONSE")
        text, score, extracts = _best_extract(raw_hit.get("extracts"))
        tie_key = json.dumps(
            {
                "webUrl": raw_hit.get("webUrl"),
                "resourceMetadata": raw_hit.get("resourceMetadata"),
                "resourceId": raw_hit.get("resourceId"),
                "itemId": raw_hit.get("itemId"),
                "entityUrl": raw_hit.get("entityUrl"),
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            default=str,
        )
        provisional.append((index, score, {"raw": raw_hit, "text": text, "extracts": extracts}, tie_key))

    # The API documents results and extracts as unordered. A benchmark-derived
    # score-descending order is valid only when every returned hit has a score.
    # With any missing score, preserve response order and declare unranked so
    # rank-sensitive metrics are withheld rather than sorted on missing data.
    all_scored = bool(provisional) and all(score is not None for _, score, _, _ in provisional)
    if all_scored:
        provisional.sort(key=lambda item: (-(item[1] or 0.0), item[3]))
    hits: list[RetrievedHit] = []
    for rank, (source_index, score, info, _tie_key) in enumerate(provisional[:limit], start=1):
        raw_hit = info["raw"]
        web_url = raw_hit.get("webUrl")
        source_url = web_url.strip() if isinstance(web_url, str) and web_url.strip() else None
        metadata = raw_hit.get("resourceMetadata") if isinstance(raw_hit.get("resourceMetadata"), dict) else {}
        resolution = resolver.resolve(candidates=[source_url]) or resolver.resolve_metadata(metadata)
        title = clean_display_text(metadata.get("title") or metadata.get("Title") or "", limit=500)
        if not title and source_url:
            title = urlsplit(source_url).path.rsplit("/", 1)[-1] or source_url
        resource_type = raw_hit.get("resourceType")
        hits.append(
            RetrievedHit(
                rank=rank,
                document_id=resolution.document_id if resolution else None,
                title=title,
                text=str(info["text"]),
                source_url=source_url,
                score=score,
                score_kind="copilot_relevance_score" if score is not None else "none",
                metadata={
                    "resource_type": resource_type if isinstance(resource_type, str) else None,
                    "resource_metadata": metadata,
                    "sensitivity_label": raw_hit.get("sensitivityLabel"),
                    "extracts": info["extracts"],
                    "source_index": source_index,
                    "resolution_method": resolution.method if resolution else None,
                },
                native_ids={
                    "webUrl": source_url or "",
                    "source_index": str(source_index),
                },
            )
        )
    return hits


class CopilotRetrievalProvider(Provider):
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
        self.data_source = str(settings.get("data_source", "sharePoint"))
        if self.data_source not in DATA_SOURCES:
            raise ProviderInputError(
                f"data_source must be one of {', '.join(DATA_SOURCES)}. Retrieval API accepts one dataSource per request.",
                code="INVALID_DATA_SOURCE",
            )
        metadata = settings.get("resource_metadata", ["title", "author"])
        if not isinstance(metadata, list) or not all(isinstance(item, str) and item for item in metadata):
            raise ProviderInputError("resource_metadata must be a list of non-empty property names")
        self.resource_metadata = metadata
        configuration = settings.get("data_source_configuration")
        if configuration is not None and not isinstance(configuration, dict):
            raise ProviderInputError("data_source_configuration must be an object when supplied")
        self.data_source_configuration = configuration
        self.billing_mode = str(settings.get("billing_mode", "unknown"))
        if self.billing_mode not in {"unknown", "copilot_license", "payg_preview"}:
            raise ProviderInputError("billing_mode must be unknown, copilot_license, or payg_preview")
        self.token_env = str(settings.get("token_env", DEFAULT_TOKEN_ENV))

    def validate_filters(self, filters: dict[str, Any]) -> None:
        if filters:
            build_copilot_filter(filters, data_source=self.data_source)

    def _request(
        self,
        query: Query,
        *,
        limit: int,
        timeout_seconds: float,
        filter_expression: str | None,
    ) -> tuple[dict[str, Any], dict[str, Any], str]:
        body: dict[str, Any] = {
            "queryString": query.text,
            "dataSource": self.data_source,
            "maximumNumberOfResults": limit,
        }
        if filter_expression:
            body["filterExpression"] = filter_expression
        if self.resource_metadata:
            body["resourceMetadata"] = self.resource_metadata
        if self.data_source_configuration:
            body["dataSourceConfiguration"] = self.data_source_configuration
        request_diagnostics = {
            "dataSource": self.data_source,
            "maximumNumberOfResults": limit,
            "filterExpressionPresent": bool(filter_expression),
            "filterExpression": filter_expression,
            "queryStringCharacters": len(query.text),
        }
        if self.fixture_responses is not None:
            if query.id not in self.fixture_responses:
                raise ProviderError(
                    f"Fixture response is missing for query '{query.id}'.",
                    code="FIXTURE_MISSING",
                )
            raw = self.fixture_responses[query.id]
            if not isinstance(raw, dict):
                raise ProviderError("Fixture response must be a JSON object.", code="FIXTURE_INVALID")
            return raw, request_diagnostics, "fixture"
        token = resolve_token(self.token_env, provider="graph")
        if not token:
            raise ProviderAuthError(
                f"No delegated access token found in ${self.token_env}. Set a token with delegated "
                "Files.Read.All + Sites.Read.All for SharePoint/OneDrive, or ExternalItem.Read.All for connectors."
            )
        response = self.transport.request(
            "POST",
            COPILOT_RETRIEVAL_ENDPOINT,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            json_body=body,
            timeout=timeout_seconds,
        )
        if not 200 <= response.status < 300:
            raise map_http_error(response, provider="Microsoft 365 Copilot Retrieval API")
        raw = response.json()
        return raw, request_diagnostics, "live"

    def execute(self, query: Query, *, limit: int, timeout_seconds: float) -> RetrievalResponse:
        if len(query.text) > 1500:
            raise ProviderInputError(
                "The Retrieval API documents a 1,500-character queryString limit; this query exceeds it.",
                code="QUERY_TOO_LONG",
            )
        filter_expression: str | None = None
        if query.filters:
            filter_expression = build_copilot_filter(query.filters, data_source=self.data_source)
        raw, request_diagnostics, mode = self._request(
            query,
            limit=limit,
            timeout_seconds=timeout_seconds,
            filter_expression=filter_expression,
        )
        resolver = self.resolver or DocumentResolver([])
        hits = normalize_copilot_response(
            raw, provider_id=self.config.id, query_id=query.id, limit=limit, resolver=resolver
        )
        all_hits_scored = bool(hits) and all(hit.score is not None for hit in hits)
        ranking_policy = "score_desc_derived" if all_hits_scored else "unranked"
        scored_hits = sum(1 for hit in hits if hit.score is not None)
        request_id = raw.get("requestId") if isinstance(raw.get("requestId"), str) else None
        if mode == "fixture":
            cost = CostObservation(
                amount=None,
                currency="USD",
                basis="unknown",
                note="Fixture replay is not a live API call. No cost, credits, or billing evidence is inferred; "
                "the configured billing_mode applies only to live execution.",
            )
        elif self.billing_mode == "payg_preview":
            cost = CostObservation(
                amount=0.10,
                currency="USD",
                basis="estimated",
                note="Preview pay-as-you-go price of $0.10 per API call; no SLA. Preview pricing may change. "
                "Only eligible non-Copilot-licensed tenant-level data sources qualify.",
                pricing_source="https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api/ai-services/retrieval/paygo-retrieval",
            )
        elif self.billing_mode == "copilot_license":
            cost = CostObservation(
                amount=0.0,
                currency="USD",
                basis="not_billed",
                note="Documented as available at no extra cost to users with a Microsoft 365 Copilot add-on license; "
                "verify tenant entitlement and terms.",
                pricing_source=COPILOT_RETRIEVAL_DOCS_URL,
            )
        else:
            cost = CostObservation(
                amount=None,
                currency="USD",
                basis="unknown",
                note="Billing mode not asserted. The API is either license-included or pay-as-you-go preview depending on tenant entitlement.",
                pricing_source=COPILOT_RETRIEVAL_DOCS_URL,
            )
        return RetrievalResponse(
            provider_id=self.config.id,
            query_id=query.id,
            hits=hits,
            ranking_policy=ranking_policy,
            score_semantics=(
                "Maximum extract relevanceScore (cosine similarity, provider-normalized 0–1); used to derive rank only when every returned hit is scored."
                if ranking_policy == "score_desc_derived"
                else "API results are unordered and at least one returned hit lacks a numeric relevanceScore; no derived rank is valid (unranked)."
            ),
            source_unit="document",
            raw_response=raw,
            usage=UsageObservation(api_calls=1 if mode == "live" else None),
            cost=cost,
            diagnostics={
                "execution_mode": mode,
                "request": request_diagnostics,
                "returned_hits": len(hits),
                "scored_hits": scored_hits,
                "missing_score_hits": len(hits) - scored_hits,
                "raw_retrieval_hits": len(raw.get("retrievalHits", [])) if isinstance(raw.get("retrievalHits"), list) else None,
                "results_are_documented_unordered": True,
                "ranking_policy": (
                    "derived score-descending from best extract relevanceScore; ties use a canonical stable key, not unstable API response order"
                    if ranking_policy == "score_desc_derived"
                    else "unranked: response order preserved because one or more hits lacked a score"
                ),
            },
            request_id=request_id,
        )


def copilot_capabilities(*, provider_id: str, execution_mode: str = "live") -> ProviderCapabilities:
    fixture = execution_mode == "fixture"
    return ProviderCapabilities(
        provider_id=provider_id,
        display_name="M365 Copilot Retrieval" + (" (fixture)" if fixture else ""),
        family="microsoft-365",
        description="Microsoft 365 Copilot Retrieval API: extracts from the hybrid Microsoft 365 index for SharePoint, OneDrive, or Copilot connectors.",
        document_retrieval=True,
        passage_retrieval=True,
        metadata_filters=True,
        filter_description="KQL over documented SharePoint/OneDrive properties (path, file extension, filename, file type, title, author, site, modified time, sensitivity label). Connector externalItem filters and unsupported canonical filters are refused rather than run unfiltered.",
        pagination=False,
        relevance_scores=True,
        score_semantics="Extract relevanceScore is documented as cosine similarity normalized 0–1. A derived score-descending rank is reported only when every returned hit has a numeric score; any missing score makes the response unranked.",
        citations=True,
        permission_trimming="provider",
        cost_metadata=True,
        freshness_metadata=False,
        max_top_k=25,
        result_unit="document",
        ranking_policy="score_desc_derived",
        auth_requirements="Delegated OAuth bearer token. SharePoint/OneDrive: Files.Read.All + Sites.Read.All. Connectors: ExternalItem.Read.All. App-only unsupported.",
        licensing="Included with a Microsoft 365 Copilot add-on license, or pay-as-you-go preview ($0.10/API call at access date) for eligible tenant-level sources; verify entitlement.",
        maturity="fixture" if fixture else "preview",
        live_verified=False,
        notes=[
            "Results and extracts are documented as unordered; document rank is benchmark-derived only when every returned hit has a relevanceScore, otherwise ranking_policy=unranked.",
            "externalItem data sources are accepted without filters, but canonical filters are refused because connector queryable fields are deployment-specific and invalid KQL may run unfiltered.",
            "At most 25 documents per request; 200 requests/user/hour documented. Query string limit 1,500 characters.",
            "One dataSource per request. Sensitivity labels and resourceMetadata are preserved locally.",
            "Invalid KQL can silently run unfiltered, so this adapter only emits allowlisted KQL and fails closed on unsupported filters.",
        ],
    )

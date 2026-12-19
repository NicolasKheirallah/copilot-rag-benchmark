"""Microsoft Graph Search adapter for SharePoint/OneDrive file content."""

from __future__ import annotations

import re
from typing import Any

from ..errors import InvalidFilterError, ProviderError, ProviderInputError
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
from .filters import build_graph_kql_filter
from .http import HttpTransport, UrllibTransport
from .microsoft_common import clean_display_text, map_http_error, resolve_token
from .resolver import DocumentResolver

GRAPH_SEARCH_ENDPOINT = "https://graph.microsoft.com/v1.0/search/query"
GRAPH_SEARCH_DOCS_URL = "https://learn.microsoft.com/en-us/graph/api/resources/search-api-overview?view=graph-rest-1.0"
DEFAULT_TOKEN_ENV = "COPILOT_RAG_GRAPH_TOKEN"
SUPPORTED_ENTITY_TYPES = ("driveItem", "listItem")
_GRAPH_QUERY_STRUCTURAL = re.compile(r'[()\[\]{}"\\\r\n]')
_GRAPH_QUERY_OPERATOR = re.compile(
    r"\b(?:AND|OR|NOT|NEAR|ONEAR|WORDS|PHRASE|XOR|LIKE|EQUIVALENCE|SYNOPSIS|XRANK)\b",
    re.IGNORECASE,
)


def build_graph_query_string(query_text: str, filters: dict[str, Any]) -> str:
    """Combine free-text terms and a canonical filter without letting the
    query text leave the filter's KQL group.

    Graph Search has no separate filter field: KQL is embedded in
    ``query.queryString``. Raw query text containing boolean operators or
    grouping/punctuation can therefore change or escape the filter scope.
    Because KQL has no general-purpose quoting that preserves free-text
    semantics for every input, refuse ambiguous text instead of silently
    rewriting it or sending a bypassable filter. Safe filtered queries remain
    wrapped as one group AND the allowlisted filter expression.
    """

    expression = build_graph_kql_filter(filters)
    if _GRAPH_QUERY_STRUCTURAL.search(query_text) or _GRAPH_QUERY_OPERATOR.search(query_text):
        raise InvalidFilterError(
            "Graph Search filters are embedded as KQL in queryString. Query text containing "
            "parentheses, quotes, backslashes, newlines, or KQL operator keywords cannot be "
            "scoped safely and is refused before any request is sent.",
            code="UNSAFE_GRAPH_FILTER_QUERY",
        )
    return f"({query_text}) AND ({expression})"


def _graph_title(resource: dict[str, Any], fields: dict[str, Any]) -> str:
    for value in (fields.get("title"), resource.get("name"), resource.get("displayName")):
        if isinstance(value, str) and value.strip():
            return clean_display_text(value, limit=500)
    return ""


def normalize_graph_response(
    raw: dict[str, Any],
    *,
    provider_id: str,
    query_id: str,
    limit: int,
    resolver: DocumentResolver,
) -> list[RetrievedHit]:
    values = raw.get("value")
    if values is None:
        raise ProviderError("Malformed Graph Search response: value is missing.", code="MALFORMED_PROVIDER_RESPONSE")
    if not isinstance(values, list):
        raise ProviderError("Malformed Graph Search response: value must be an array.", code="MALFORMED_PROVIDER_RESPONSE")
    flat_hits: list[dict[str, Any]] = []
    for response_index, response in enumerate(values):
        if not isinstance(response, dict):
            raise ProviderError("Malformed Graph Search response: response item must be an object.", code="MALFORMED_PROVIDER_RESPONSE")
        containers = response.get("hitsContainers", [])
        if not isinstance(containers, list):
            raise ProviderError("Malformed Graph Search response: hitsContainers must be an array.", code="MALFORMED_PROVIDER_RESPONSE")
        for container_index, container in enumerate(containers):
            if not isinstance(container, dict):
                raise ProviderError("Malformed Graph Search response: hits container must be an object.", code="MALFORMED_PROVIDER_RESPONSE")
            hits = container.get("hits", [])
            if not isinstance(hits, list):
                raise ProviderError("Malformed Graph Search response: hits must be an array.", code="MALFORMED_PROVIDER_RESPONSE")
            for hit_index, hit in enumerate(hits):
                if not isinstance(hit, dict):
                    raise ProviderError("Malformed Graph Search response: each hit must be an object.", code="MALFORMED_PROVIDER_RESPONSE")
                flat_hits.append(
                    {
                        "hit": hit,
                        "response_index": response_index,
                        "container_index": container_index,
                        "hit_index": hit_index,
                        "container": container,
                    }
                )
    # Graph documents SharePoint/OneDrive results as relevance-sorted by default.
    # Preserve the provider's returned order; rank ordinal is not a score.
    result: list[RetrievedHit] = []
    for position, envelope in enumerate(flat_hits[:limit], start=1):
        hit = envelope["hit"]
        resource = hit.get("resource")
        if resource is not None and not isinstance(resource, dict):
            raise ProviderError("Malformed Graph Search response: resource must be an object.", code="MALFORMED_PROVIDER_RESPONSE")
        resource = resource or {}
        fields: dict[str, Any] = {}
        if isinstance(resource.get("fields"), dict):
            fields.update(resource["fields"])
        list_item = resource.get("listItem")
        if isinstance(list_item, dict) and isinstance(list_item.get("fields"), dict):
            fields.update(list_item["fields"])
        web_url = resource.get("webUrl") if isinstance(resource.get("webUrl"), str) else None
        resource_id = resource.get("id") if isinstance(resource.get("id"), str) else None
        hit_id = hit.get("hitId") if isinstance(hit.get("hitId"), str) else None
        resolution = resolver.resolve(candidates=[web_url, resource_id, hit_id])
        summary = clean_display_text(hit.get("summary"), limit=20_000)
        rank_value = hit.get("rank")
        title = _graph_title(resource, fields)
        if not title and web_url:
            title = web_url.rstrip("/").rsplit("/", 1)[-1]
        result.append(
            RetrievedHit(
                rank=position,
                document_id=resolution.document_id if resolution else None,
                title=title,
                text=summary,
                source_url=web_url,
                score=None,
                score_kind="ordinal_rank_only",
                metadata={
                    "resource_type": resource.get("@odata.type"),
                    "provider_rank": rank_value if isinstance(rank_value, int) and not isinstance(rank_value, bool) else None,
                    "hit_id": hit_id,
                    "fields": fields,
                    "resolve_method": resolution.method if resolution else None,
                    "container_index": envelope["container_index"],
                    "response_index": envelope["response_index"],
                },
                native_ids={key: value for key, value in {"hitId": hit_id, "resourceId": resource_id, "webUrl": web_url}.items() if value},
            )
        )
    return result


class GraphSearchProvider(Provider):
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
        entity_types = settings.get("entity_types", ["driveItem"])
        if not isinstance(entity_types, list) or not entity_types or any(
            value not in SUPPORTED_ENTITY_TYPES for value in entity_types
        ):
            raise ProviderInputError(
                "entity_types for this adapter must be a non-empty subset of driveItem and listItem."
            )
        self.entity_types = list(dict.fromkeys(entity_types))
        self.page_size = int(settings.get("page_size", 25))
        if not 1 <= self.page_size <= 1000:
            raise ProviderInputError("page_size must be between 1 and 1000 for SharePoint/OneDrive Search.")
        fields = settings.get("fields")
        if fields is not None and (not isinstance(fields, list) or not all(isinstance(item, str) and item for item in fields)):
            raise ProviderInputError("fields must be a list of property names when supplied")
        self.fields = fields
        self.token_env = str(settings.get("token_env", DEFAULT_TOKEN_ENV))

    def validate_filters(self, filters: dict[str, Any]) -> None:
        if filters:
            build_graph_kql_filter(filters)

    def validate_query_filters(self, query: Query) -> None:
        super().validate_query_filters(query)
        if query.filters:
            build_graph_query_string(query.text, query.filters)

    def validate_request(self, query: Query, limit: int) -> None:
        super().validate_request(query, limit)
        if query.filters:
            build_graph_query_string(query.text, query.filters)

    def execute(self, query: Query, *, limit: int, timeout_seconds: float) -> RetrievalResponse:
        query_string = query.text
        if query.filters:
            query_string = build_graph_query_string(query.text, query.filters)
        requested_size = min(max(limit, self.page_size), 1000)
        search_request: dict[str, Any] = {
            "entityTypes": self.entity_types,
            "query": {"queryString": query_string},
            "from": 0,
            "size": requested_size,
        }
        if self.fields:
            search_request["fields"] = self.fields
        body = {"requests": [search_request]}
        mode = "live"
        if self.fixture_responses is not None:
            mode = "fixture"
            if query.id not in self.fixture_responses:
                raise ProviderError(f"Fixture response is missing for query '{query.id}'.", code="FIXTURE_MISSING")
            raw = self.fixture_responses[query.id]
            if not isinstance(raw, dict):
                raise ProviderError("Fixture response must be a JSON object.", code="FIXTURE_INVALID")
        else:
            token = resolve_token(self.token_env, provider="graph")
            if not token:
                raise ProviderError(
                    f"No delegated access token found in ${self.token_env}. Graph Search requires delegated "
                    "permissions for the selected entity types (for example Files.Read.All and Sites.Read.All).",
                    code="PROVIDER_AUTH_REQUIRED",
                )
            response = self.transport.request(
                "POST",
                GRAPH_SEARCH_ENDPOINT,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                },
                json_body=body,
                timeout=timeout_seconds,
            )
            if not 200 <= response.status < 300:
                raise map_http_error(response, provider="Microsoft Graph Search API")
            raw = response.json()
        resolver = self.resolver or DocumentResolver([])
        hits = normalize_graph_response(
            raw, provider_id=self.config.id, query_id=query.id, limit=limit, resolver=resolver
        )
        all_values = raw.get("value") if isinstance(raw.get("value"), list) else []
        containers = [
            container
            for value in all_values
            if isinstance(value, dict) and isinstance(value.get("hitsContainers"), list)
            for container in value["hitsContainers"]
            if isinstance(container, dict)
        ]
        total = sum(int(container.get("total") or 0) for container in containers if str(container.get("total") or "0").isdigit())
        more = any(bool(container.get("moreResultsAvailable")) for container in containers)
        return RetrievalResponse(
            provider_id=self.config.id,
            query_id=query.id,
            hits=hits,
            ranking_policy="provider_order",
            score_semantics="Provider relevance order for SharePoint/OneDrive. Graph exposes rank ordinal, not a numeric relevance score; ordinal rank is diagnostic only.",
            source_unit="document",
            raw_response=raw,
            usage=UsageObservation(api_calls=1 if mode == "live" else None),
            cost=CostObservation(
                amount=None,
                basis="unknown",
                note="No separate per-call Search API price was identified in the reviewed public documentation; "
                "verify licensing and metering for your tenant. No consumption data is invented.",
                pricing_source=GRAPH_SEARCH_DOCS_URL,
            ),
            diagnostics={
                "execution_mode": mode,
                "requested_size": requested_size,
                "entity_types": self.entity_types,
                "returned_hits": len(hits),
                "total_reported": total,
                "more_results_available": more,
                "provider_order_preserved": True,
                "query_had_canonical_filters": bool(query.filters),
            },
        )


def graph_capabilities(*, provider_id: str, execution_mode: str = "live") -> ProviderCapabilities:
    fixture = execution_mode == "fixture"
    return ProviderCapabilities(
        provider_id=provider_id,
        display_name="Graph Search" + (" (fixture)" if fixture else ""),
        family="microsoft-365",
        description="Microsoft Search through Microsoft Graph for SharePoint and OneDrive driveItem/listItem content.",
        document_retrieval=True,
        passage_retrieval=False,
        metadata_filters=True,
        filter_description="KQL scoping embedded in queryString for SharePoint file properties (path, file extension, filename, file type, title, author, modified time). Unsupported fields fail closed; filtered query text containing KQL operators or grouping punctuation is refused because Graph embeds filters in free text.",
        pagination=False,
        relevance_scores=False,
        score_semantics="No numeric relevance score documented. SharePoint/OneDrive results are relevance-ordered by default; Graph rank is an ordinal diagnostic.",
        citations=True,
        permission_trimming="provider",
        cost_metadata=False,
        freshness_metadata=False,
        max_top_k=1000,
        result_unit="document",
        ranking_policy="provider_order",
        auth_requirements="Delegated Graph token; at least Files.Read.All + Sites.Read.All for files. Graph Search supports some application permissions, not used by this adapter.",
        licensing="No separate per-call Search API price identified in reviewed public docs; verify Microsoft 365 licensing and throttling limits for your tenant.",
        maturity="fixture" if fixture else "ga",
        live_verified=False,
        notes=[
            "This adapter searches driveItem/listItem content for SharePoint and OneDrive only; it is not Microsoft 365 Copilot semantic retrieval.",
            "The API supports `from`/`size` paging, but this benchmark adapter requests only the first page (`from=0`) large enough for top-K and records `moreResultsAvailable`. Pagination is declared unsupported rather than overclaimed; implement and verify page traversal before changing this capability.",
            "Graph Search's `rank` is ordinal. Do not compare it numerically with relevance scores from other providers.",
            "A `listItem` hit and a `driveItem` hit can describe the same file; the adapter preserves the provider response and evaluation deduplicates mapped doc ids for ranking metrics while reporting duplicate rate.",
        ],
    )

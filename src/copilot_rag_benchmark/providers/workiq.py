"""Microsoft Work IQ `retrieve` tool adapter (MCP).

The `retrieve` tool is public preview at the documentation date. This module
implements fixture-backed normalization and an optional live transport via the
official MCP Python SDK. Live behavior is intentionally marked unverified in
this repository because no tenant credentials are available.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
from typing import Any
from urllib.parse import urlsplit

from ..content_policy import content_protection_allowed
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
from .http import redact_sensitive_text
from .microsoft_common import map_http_error, resolve_token  # noqa: F401 - map_http_error is re-exported for tests
from .resolver import DocumentResolver

WORKIQ_MCP_URL = "https://workiq.svc.cloud.microsoft/mcp"
WORKIQ_RETRIEVE_DOCS_URL = (
    "https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/mcp/retrieve"
)
WORKIQ_PAYLOAD_KEY = "application/vnd.ms-workiq.retrieval"
DEFAULT_TOKEN_ENV = "COPILOT_RAG_WORKIQ_TOKEN"
SUPPORTED_STRATEGIES = ("grounding", "copilot")
SUPPORTED_CAPABILITIES = (
    "People",
    "Meetings",
    "OneDriveAndSharePoint",
    "Email",
    "TeamsMessages",
    "GraphConnectors",
)


def _validated_capabilities(value: Any) -> list[dict[str, Any]] | None:
    if value in (None, []):
        return None
    if not isinstance(value, list):
        raise ProviderInputError("capabilities must be an array when supplied")
    result: list[dict[str, Any]] = []
    for item in value:
        if not isinstance(item, dict):
            raise ProviderInputError("each Work IQ capability entry must be an object")
        name = item.get("name")
        if name not in SUPPORTED_CAPABILITIES:
            if name == "Dataverse":
                raise ProviderInputError(
                    "Dataverse is present in the Work IQ schema but is documented as not currently supported for retrieval."
                )
            raise ProviderInputError(f"Unsupported Work IQ capability: {name!r}")
        clean: dict[str, Any] = {"name": name}
        if name == "Email":
            mailbox = item.get("shared_mailbox")
            if mailbox is not None:
                if not isinstance(mailbox, str) or not mailbox.strip():
                    raise ProviderInputError("Email.shared_mailbox must be a non-empty string")
                clean["shared_mailbox"] = mailbox
        elif name == "OneDriveAndSharePoint":
            locations = item.get("items_by_url")
            if locations is not None:
                if not isinstance(locations, list) or not locations:
                    raise ProviderInputError("OneDriveAndSharePoint.items_by_url must be a non-empty array")
                cleaned_locations = []
                for location in locations:
                    if not isinstance(location, dict) or not isinstance(location.get("url"), str):
                        raise ProviderInputError("each items_by_url entry must contain a string url")
                    url = location["url"].strip()
                    if not url.lower().startswith("https://"):
                        raise ProviderInputError("items_by_url requires canonical HTTPS SharePoint or OneDrive URLs")
                    cleaned_locations.append({"url": url})
                clean["items_by_url"] = cleaned_locations
        elif name == "GraphConnectors":
            connections = item.get("connections")
            if not isinstance(connections, list) or not connections:
                raise ProviderInputError("GraphConnectors requires a non-empty connections array")
            cleaned_connections = []
            for connection in connections:
                if not isinstance(connection, dict) or not isinstance(connection.get("connection_id"), str):
                    raise ProviderInputError("each GraphConnectors connection requires a string connection_id")
                cleaned_connection: dict[str, Any] = {"connection_id": connection["connection_id"]}
                terms = connection.get("additional_search_terms")
                if terms is not None:
                    if not isinstance(terms, str):
                        raise ProviderInputError("additional_search_terms must be a string")
                    cleaned_connection["additional_search_terms"] = terms
                cleaned_connections.append(cleaned_connection)
            clean["connections"] = cleaned_connections
        # Capabilities without extra fields in the reviewed docs carry only name.
        allowed_extra = {
            "OneDriveAndSharePoint": {"items_by_url"},
            "Email": {"shared_mailbox"},
            "GraphConnectors": {"connections"},
        }.get(name, set())
        unexpected = set(item) - {"name"} - allowed_extra
        if unexpected:
            raise ProviderInputError(
                f"Unsupported field(s) for {name}: {', '.join(sorted(unexpected))}. "
                "This adapter refuses to forward unverified schema fields."
            )
        result.append(clean)
    return result


def _workiq_type_matches(value: Any, allowed: list[str]) -> bool:
    if value is None:
        return "null" in allowed
    if "string" in allowed and isinstance(value, str):
        return True
    if "array" in allowed and isinstance(value, list):
        return True
    if "object" in allowed and isinstance(value, dict):
        return True
    if "boolean" in allowed and isinstance(value, bool):
        return True
    if "integer" in allowed and isinstance(value, int) and not isinstance(value, bool):
        return True
    return "number" in allowed and isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_workiq_retrieve_schema(schema: Any, arguments: dict[str, Any]) -> str:
    """Validate our configured retrieve arguments against live tools/list schema.

    Returns a canonical digest of the schema. This intentionally accepts only a
    JSON Schema-shaped object with nonempty properties and standard scalar/array
    types so preview drift fails closed before a billed retrieve call.
    """

    if not isinstance(schema, dict):
        raise ProviderError(
            "Work IQ tools/list returned a malformed retrieve inputSchema (expected an object).",
            code="WORKIQ_SCHEMA_INVALID",
            retryable=False,
        )
    root_type = schema.get("type")
    if root_type is not None and root_type != "object":
        raise ProviderError("Work IQ retrieve inputSchema must describe an object.", code="WORKIQ_SCHEMA_INVALID", retryable=False)
    properties = schema.get("properties")
    if not isinstance(properties, dict) or not properties:
        raise ProviderError(
            "Work IQ retrieve inputSchema has no usable properties mapping.",
            code="WORKIQ_SCHEMA_INVALID",
            retryable=False,
        )
    unsupported = sorted(name for name in arguments if name not in properties)
    if unsupported:
        raise ProviderInputError(
            "The live retrieve tool schema does not expose configured argument(s): " + ", ".join(unsupported)
        )
    required = schema.get("required", [])
    if not isinstance(required, list) or any(not isinstance(name, str) for name in required):
        raise ProviderError("Work IQ retrieve inputSchema has a malformed required list.", code="WORKIQ_SCHEMA_INVALID", retryable=False)
    missing = sorted(name for name in required if name not in arguments)
    if missing:
        raise ProviderInputError(
            "The live retrieve tool schema requires argument(s) this adapter does not supply: " + ", ".join(missing)
        )
    for name, value in arguments.items():
        spec = properties[name]
        if not isinstance(spec, dict):
            raise ProviderError(f"Work IQ retrieve schema for '{name}' is not an object.", code="WORKIQ_SCHEMA_INVALID", retryable=False)
        declared = spec.get("type")
        if declared is None:
            continue
        allowed = [declared] if isinstance(declared, str) else declared
        supported = {"null", "string", "array", "object", "boolean", "integer", "number"}
        if not isinstance(allowed, list) or not allowed or any(not isinstance(item, str) or item not in supported for item in allowed):
            raise ProviderError(f"Work IQ retrieve schema for '{name}' declares an unsupported type.", code="WORKIQ_SCHEMA_INVALID", retryable=False)
        if not _workiq_type_matches(value, allowed):
            raise ProviderInputError(
                f"Configured value for Work IQ retrieve argument '{name}' does not match the live schema type: "
                + ", ".join(allowed)
            )
    try:
        canonical = json.dumps(schema, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ProviderError("Work IQ retrieve inputSchema is not JSON-serializable.", code="WORKIQ_SCHEMA_INVALID", retryable=False) from exc
    return hashlib.sha256(canonical).hexdigest()


def _title_from_metadata(metadata: Any) -> str:
    if not isinstance(metadata, dict):
        return ""
    preferred_keys = ("title", "subject", "name", "fileName", "filename")
    for key in preferred_keys:
        value = metadata.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()[:500]
    for value in metadata.values():
        if isinstance(value, dict):
            nested = _title_from_metadata(value)
            if nested:
                return nested
    return ""


def normalize_workiq_tool_result(
    tool_result: dict[str, Any],
    *,
    provider_id: str,
    query_id: str,
    limit: int,
    resolver: DocumentResolver,
) -> tuple[list[RetrievedHit], dict[str, Any]]:
    if not isinstance(tool_result, dict):
        raise ProviderError("Malformed Work IQ tool result.", code="MALFORMED_PROVIDER_RESPONSE")
    if bool(tool_result.get("isError")):
        raise ProviderError(
            "Work IQ MCP returned isError=true. This adapter does not retry tool errors automatically.",
            code="WORKIQ_TOOL_ERROR",
            retryable=False,
        )
    structured = tool_result.get("structuredContent")
    if not isinstance(structured, dict):
        raise ProviderError(
            "Work IQ response is missing structuredContent; MCP content[] is not an authoritative retrieval payload.",
            code="MALFORMED_PROVIDER_RESPONSE",
        )
    payload = structured.get(WORKIQ_PAYLOAD_KEY)
    if not isinstance(payload, dict):
        raise ProviderError(
            f"Work IQ response is missing structuredContent['{WORKIQ_PAYLOAD_KEY}'].",
            code="MALFORMED_PROVIDER_RESPONSE",
        )
    stopped_reason = payload.get("stoppedReason")
    if stopped_reason != "completed":
        error_code = payload.get("errorCode")
        error_message = payload.get("error")
        if isinstance(error_message, dict):
            error_message = error_message.get("message")
        details = f" errorCode={error_code}" if error_code else ""
        message = f"Work IQ retrieval stopped with reason {stopped_reason!r}.{details}"
        if isinstance(error_message, str) and error_message:
            message += f" {redact_sensitive_text(error_message)[:300]}"
        if payload.get("retryAfterSeconds") is not None:
            message += f" retryAfterSeconds={payload.get('retryAfterSeconds')}"
        raise ProviderError(
            message + " Policy, consent, billing, and access denials require human review and are not retried.",
            code="WORKIQ_RETRIEVAL_NOT_COMPLETED",
            retryable=False,
        )
    results = payload.get("results")
    if results is None:
        raise ProviderError("Malformed Work IQ retrieval payload: results is missing.", code="MALFORMED_PROVIDER_RESPONSE")
    if not isinstance(results, list):
        raise ProviderError("Malformed Work IQ retrieval payload: results must be an array.", code="MALFORMED_PROVIDER_RESPONSE")
    hits: list[RetrievedHit] = []
    withheld_statuses: list[str] = []
    for position, result in enumerate(results):
        if len(hits) >= limit:
            break
        if not isinstance(result, dict):
            raise ProviderError("Malformed Work IQ retrieval payload: each result must be an object.", code="MALFORMED_PROVIDER_RESPONSE")
        markdown = result.get("markdown")
        if markdown is not None and not isinstance(markdown, str):
            raise ProviderError("Malformed Work IQ retrieval payload: result markdown must be a string.", code="MALFORMED_PROVIDER_RESPONSE")
        content_protection = result.get("contentProtection")
        if not content_protection_allowed(content_protection):
            if isinstance(content_protection, dict):
                status = content_protection.get("status")
                label = str(status) if isinstance(status, str) and status else "unrecognized"
                if label.strip().casefold() == "allowed":
                    label = "unrecognized"
                withheld_statuses.append(label)
            elif content_protection is None:
                withheld_statuses.append("missing")
            else:
                withheld_statuses.append("unrecognized")
            continue
        web_url = result.get("webUrl") if isinstance(result.get("webUrl"), str) else None
        resource_id = result.get("resourceId") if isinstance(result.get("resourceId"), str) else None
        item_id = result.get("itemId") if isinstance(result.get("itemId"), str) else None
        entity_url = result.get("entityUrl") if isinstance(result.get("entityUrl"), str) else None
        metadata = result.get("resourceMetadata") if isinstance(result.get("resourceMetadata"), dict) else {}
        resolution = resolver.resolve(candidates=[web_url, resource_id, item_id, entity_url]) or resolver.resolve_metadata(metadata)
        title = _title_from_metadata(metadata)
        if not title and web_url:
            title = urlsplit(web_url).path.rstrip("/").rsplit("/", 1)[-1] or web_url
        relevance = result.get("relevanceScore")
        score = float(relevance) if isinstance(relevance, (int, float)) and not isinstance(relevance, bool) else None
        result_id = result.get("id") if isinstance(result.get("id"), str) else None
        hits.append(
            RetrievedHit(
                rank=len(hits) + 1,
                document_id=resolution.document_id if resolution else None,
                passage_id=f"{query_id}:{result_id or position}",
                title=title,
                text=markdown or "",
                source_url=web_url,
                score=score,
                score_kind="workiq_relevance_score" if score is not None else "none",
                metadata={
                    "result_id": result_id,
                    "entity_type": result.get("entityType"),
                    "entity_url": entity_url,
                    "content_protection": content_protection,
                    "sensitivity_label": result.get("sensitivityLabel"),
                    "resource_metadata": metadata,
                    "resolution_method": resolution.method if resolution else None,
                },
                native_ids={
                    key: value
                    for key, value in {
                        "resourceId": resource_id,
                        "webUrl": web_url,
                        "entityUrl": entity_url,
                        "driveId": result.get("driveId") if isinstance(result.get("driveId"), str) else None,
                        "itemId": item_id,
                    }.items()
                    if value
                },
            )
        )
    diagnostics = {
        "result_count_reported": payload.get("resultCount"),
        "stopped_reason": stopped_reason,
        "withheld_content_protection_count": len(withheld_statuses),
        "withheld_content_protection_statuses": withheld_statuses,
        "conversation_id": payload.get("conversationId"),
        "search_metadata": payload.get("searchMetadata") if isinstance(payload.get("searchMetadata"), dict) else None,
        "returned_hits": len(hits),
        "results_are_grounding_passages": True,
    }
    return hits, diagnostics


class WorkIQRetrievalProvider(Provider):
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
        self.strategy = str(settings.get("strategy", "grounding"))
        if self.strategy not in SUPPORTED_STRATEGIES:
            raise ProviderInputError("Work IQ strategy must be 'grounding' or 'copilot'")
        self.capabilities_request = _validated_capabilities(settings.get("capabilities"))
        self.agent_id = settings.get("agent_id")
        if self.agent_id is not None and (not isinstance(self.agent_id, str) or not self.agent_id.strip()):
            raise ProviderInputError("agent_id must be a non-empty string when supplied")
        if self.agent_id and self.capabilities_request:
            raise ProviderInputError(
                "Work IQ rejects combining a nondefault agentId with a non-empty capabilities array; choose one scope."
            )
        if self.capabilities_request:
            for capability in self.capabilities_request:
                if capability["name"] == "GraphConnectors" and self.strategy != "copilot":
                    raise ProviderInputError("GraphConnectors requires strategy='copilot'")
        self.token_env = str(settings.get("token_env", DEFAULT_TOKEN_ENV))

    def _arguments(self, query: Query) -> dict[str, Any]:
        arguments: dict[str, Any] = {"query": query.text, "strategy": self.strategy}
        if self.capabilities_request:
            arguments["capabilities"] = self.capabilities_request
        if self.agent_id:
            arguments["agentId"] = self.agent_id
        return arguments

    def _call_live(self, arguments: dict[str, Any], *, timeout_seconds: float) -> dict[str, Any]:
        token = resolve_token(self.token_env, provider="workiq")
        if not token:
            raise ProviderAuthError(
                f"No Work IQ delegated token found in ${self.token_env}. The app needs delegated "
                "api://workiq.svc.cloud.microsoft/WorkIQAgent.Ask with admin consent."
            )
        try:
            from mcp import ClientSession  # type: ignore[import-not-found]
            from mcp.client.streamable_http import streamablehttp_client  # type: ignore[import-not-found]
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise ProviderError(
                "The Work IQ MCP live adapter requires the optional dependency: install "
                "'copilot-rag-benchmark[mcp]'.",
                code="MCP_DEPENDENCY_MISSING",
                retryable=False,
            ) from exc

        async def operation() -> dict[str, Any]:
            async with streamablehttp_client(
                WORKIQ_MCP_URL,
                headers={"Authorization": f"Bearer {token}"},
                timeout=timeout_seconds,
                sse_read_timeout=timeout_seconds,
            ) as streams:
                read_stream, write_stream = streams[0], streams[1]
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    listed = await session.list_tools()
                    tools = getattr(listed, "tools", listed)
                    retrieve_tool = next((tool for tool in tools if getattr(tool, "name", None) == "retrieve"), None)
                    if retrieve_tool is None:
                        raise ProviderError(
                            "Work IQ tools/list did not expose the preview 'retrieve' tool. Check tenant availability and policy.",
                            code="WORKIQ_RETRIEVE_UNAVAILABLE",
                            retryable=False,
                        )
                    if hasattr(retrieve_tool, "model_dump"):
                        schema_holder = retrieve_tool.model_dump(by_alias=True, exclude_none=True)
                        schema = schema_holder.get("inputSchema", {})
                    else:
                        schema = getattr(retrieve_tool, "inputSchema", {}) or getattr(retrieve_tool, "input_schema", {})
                    schema_sha256 = validate_workiq_retrieve_schema(schema, arguments)
                    called = await session.call_tool("retrieve", arguments=arguments)
                    if isinstance(called, dict):
                        payload = called
                    elif hasattr(called, "model_dump"):
                        payload = called.model_dump(by_alias=True, exclude_none=True)
                    else:
                        raise ProviderError(
                            "MCP SDK returned an unsupported tool-call result type.", code="MALFORMED_PROVIDER_RESPONSE"
                        )
                    return payload, {"live_schema_sha256": schema_sha256}

        try:
            return asyncio.run(operation())
        except ProviderError:
            raise
        except Exception as exc:  # transport/session failures are intentionally not auto-retried
            raise ProviderError(
                f"Work IQ MCP transport/session failed ({type(exc).__name__}). Request outcome may be unknown; "
                "the adapter does not retry automatically to avoid duplicate usage.",
                code="WORKIQ_MCP_TRANSPORT_ERROR",
                retryable=False,
            ) from exc

    def execute(self, query: Query, *, limit: int, timeout_seconds: float) -> RetrievalResponse:
        arguments = self._arguments(query)
        live_diagnostics: dict[str, str] = {}
        if self.fixture_responses is not None:
            mode = "fixture"
            if query.id not in self.fixture_responses:
                raise ProviderError(f"Fixture response is missing for query '{query.id}'.", code="FIXTURE_MISSING")
            tool_result = self.fixture_responses[query.id]
            if not isinstance(tool_result, dict):
                raise ProviderError("Fixture response must be a JSON object.", code="FIXTURE_INVALID")
        else:
            mode = "live"
            live_result = self._call_live(arguments, timeout_seconds=timeout_seconds)
            if isinstance(live_result, tuple):
                tool_result, live_diagnostics = live_result
            else:
                # Compatibility with fixture transports/tests that monkeypatch a raw payload.
                tool_result = live_result
        resolver = self.resolver or DocumentResolver([])
        hits, payload_diagnostics = normalize_workiq_tool_result(
            tool_result, provider_id=self.config.id, query_id=query.id, limit=limit, resolver=resolver
        )
        return RetrievalResponse(
            provider_id=self.config.id,
            query_id=query.id,
            hits=hits,
            ranking_policy="unranked",
            score_semantics="Work IQ result order is not documented as a relevance ranking. relevanceScore is preserved where present; its scale semantics are not documented and it is not compared numerically across providers.",
            source_unit="passage",
            raw_response=tool_result,
            usage=UsageObservation(api_calls=1 if mode == "live" else None),
            cost=CostObservation(
                amount=None,
                basis="unknown",
                note="Work IQ API is billed through usage-based Copilot Credits; per-call credit consumption and currency cost were not available in the reviewed documentation.",
                pricing_source="https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/work-iq/api-overview",
            ),
            diagnostics={
                "execution_mode": mode,
                "request": {
                    "strategy": self.strategy,
                    "capabilities": self.capabilities_request,
                    "agent_id": self.agent_id,
                    "limit_is_client_side": True,
                },
                "limit_applied_client_side": True,
                **live_diagnostics,
                **payload_diagnostics,
            },
        )


def workiq_capabilities(*, provider_id: str, execution_mode: str = "live") -> ProviderCapabilities:
    fixture = execution_mode == "fixture"
    return ProviderCapabilities(
        provider_id=provider_id,
        display_name="Work IQ retrieve" + (" (fixture)" if fixture else ""),
        family="microsoft-365",
        description="Microsoft Work IQ MCP retrieve tool: permission-trimmed grounding content and source metadata across Microsoft 365 data and connected enterprise sources.",
        document_retrieval=True,
        passage_retrieval=True,
        metadata_filters=False,
        filter_description="Source allow-list via request-level capabilities; canonical per-query metadata filters are not implemented and fail closed.",
        pagination=False,
        relevance_scores=True,
        score_semantics="Provider result order is not documented as a relevance ranking and is treated as unranked. Optional relevanceScore is preserved where returned; scale semantics are not documented.",
        citations=True,
        permission_trimming="provider",
        cost_metadata=False,
        freshness_metadata=False,
        max_top_k=None,
        result_unit="passage",
        ranking_policy="unranked",
        auth_requirements="Delegated Microsoft Entra token for Work IQ (WorkIQAgent.Ask documented for retrieve). Admin consent and tenant enablement required. App-only unsupported.",
        licensing="Usage-based via Copilot Credits under Microsoft Work IQ API terms; per-call consumption unknown in reviewed docs. Retrieve tool is public preview.",
        maturity="fixture" if fixture else "preview",
        live_verified=False,
        notes=[
            "Use tools/list at runtime as schema source of truth; this adapter validates its arguments against the live schema and fails on unknown configured arguments.",
            "The authoritative payload is structuredContent['application/vnd.ms-workiq.retrieval']; MCP content[] can be empty even when results exist.",
            "Results are grounding passages with source metadata; this is not strictly document-granularity retrieval. Cross-provider comparisons are flagged accordingly.",
            "Result array order is not documented as a relevance ranking; rank-sensitive metrics are withheld (ranking_policy=unranked).",
            "Only an explicit contentProtection status of 'allowed' is returned as a hit. Missing, blocked, failed, or unrecognized outcomes are withheld before model use and counted in diagnostics.",
            "Policy/consent/billing denials are not retried. `retrieve` is preview at the documentation date.",
        ],
    )

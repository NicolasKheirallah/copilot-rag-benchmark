"""Declarative custom REST / OpenAI-compatible retrieval adapter with SSRF checks."""

from __future__ import annotations

import ipaddress
import math
import os
import re
import socket
from typing import Any
from urllib.parse import urlencode, urlsplit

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

_PATH_PART = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*$")
_HEADER_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9-]{0,63}$")
_ENV_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,127}$")
_TOKEN_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]{0,63}$")
_DEFAULT_AUTH_ENV = "COPILOT_RAG_REST_API_KEY"
_PRESETS = {"generic", "openai-compatible"}


def _safe_field(value: Any, label: str, *, allow_blank: bool = False) -> str:
    if not isinstance(value, str):
        raise ProviderInputError(f"{label} must be a string.")
    text = value.strip()
    if allow_blank and not text:
        return ""
    if not _PATH_PART.fullmatch(text):
        raise ProviderInputError(f"{label} must be a safe field or dot-separated field path.")
    return text


def _field_path(value: Any, label: str, *, allow_blank: bool = False) -> tuple[str, ...]:
    if not isinstance(value, str):
        raise ProviderInputError(f"{label} must be a string.")
    text = value.strip()
    if not text:
        if allow_blank:
            return ()
        raise ProviderInputError(f"{label} must be a safe field or dot-separated field path.")
    parts = tuple(text.split("."))
    if any(not _PATH_PART.fullmatch(part) for part in parts):
        raise ProviderInputError(f"{label} must contain only safe dot-separated field names.")
    return parts


def _is_public_address(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    return ip.is_global and not (
        ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast
        or ip.is_reserved or ip.is_unspecified
    )


def validate_public_https_endpoint(endpoint: str) -> str:
    """Require an https URL and reject local/private/link-local destinations.

    Resolution is checked before connection; callers should still apply network
    egress controls because DNS can change between this check and the request.
    """

    parsed = urlsplit(endpoint)
    host = (parsed.hostname or "").lower()
    if (
        parsed.scheme != "https"
        or not host
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
    ):
        raise ProviderInputError("Custom REST live endpoint must be a plain https:// URL with no credentials or fragment.")
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".local", ".internal", ".localhost")):
        raise ProviderInputError("Custom REST live endpoint must not target local or internal hostnames.")
    try:
        ip = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        ip = None
    if ip is not None:
        if not _is_public_address(str(ip)):
            raise ProviderInputError("Custom REST live endpoint must resolve only to public IP addresses.")
        return endpoint
    try:
        infos = socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ProviderInputError(f"Custom REST endpoint hostname could not be resolved safely: {exc}") from exc
    addresses = {str(info[4][0]) for info in infos if info and info[4]}
    if not addresses or any(not _is_public_address(address) for address in addresses):
        raise ProviderInputError("Custom REST live endpoint must resolve only to public IP addresses.")
    return endpoint


def custom_rest_capabilities(*, provider_id: str, execution_mode: str = "live") -> ProviderCapabilities:
    fixture = execution_mode == "fixture"
    return ProviderCapabilities(
        provider_id=provider_id,
        display_name="Custom REST" + (" (fixture)" if fixture else ""),
        family="custom-rag",
        description=(
            "Declarative JSON REST adapter with explicit request preset and response field mapping. "
            "Provider scores/order reflect the configured service and are not cross-provider comparable."
        ),
        document_retrieval=True,
        metadata_filters=False,
        pagination=False,
        relevance_scores=True,
        score_semantics="provider_defined: custom REST mapping; semantics depend on the configured service",
        citations=False,
        permission_trimming="unverified",
        cost_metadata=False,
        freshness_metadata=False,
        max_top_k=None,
        result_unit="document",
        ranking_policy="provider_order",
        auth_requirements="Optional API credential from an explicitly named environment variable; HTTPS public endpoint only.",
        licensing="Depends on the configured service; no pricing is inferred.",
        maturity="unverified",
        live_verified=False,
        notes=[
            "Fixture or injected-transport tests validate mapping and guards only; no live service is verified.",
            "Metadata filters and pagination are not implemented and fail closed.",
            "Returned object order is preserved; optional scores are diagnostics, never cross-provider comparable.",
            "DNS is checked for public addresses before connection, but egress firewalls are still recommended against DNS rebinding.",
        ],
    )


class CustomRestProvider(Provider):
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
        preset = str(settings.get("request_preset", "generic")).strip().lower()
        if preset not in _PRESETS:
            raise ProviderInputError("request_preset must be generic or openai-compatible.")
        self.preset = preset
        self.method = str(settings.get("method", "POST")).strip().upper()
        if self.method not in {"POST", "GET"} or (preset == "openai-compatible" and self.method != "POST"):
            raise ProviderInputError("method must be GET/POST (openai-compatible requires POST).")
        self.endpoint = str(settings.get("endpoint", "")).strip()
        if config.execution_mode == "live":
            if not self.endpoint:
                raise ProviderInputError("Custom REST live endpoint is required.")
            self.endpoint = validate_public_https_endpoint(self.endpoint)
        else:
            self.endpoint = self.endpoint or "https://fixture.invalid"
        self.query_field = _safe_field(settings.get("query_field", "query"), "query_field")
        self.top_field = _safe_field(settings.get("top_field", "top_k"), "top_field")
        self.model = _safe_field(settings.get("model", "default"), "model")
        self.query_param = _safe_field(settings.get("query_param", "q"), "query_param")
        self.top_param = _safe_field(settings.get("top_param", "top_k"), "top_param")
        self.items_path = _field_path(settings.get("items_path", "results"), "items_path")
        self.id_field = _field_path(settings.get("id_field", "id"), "id_field")
        self.title_field = _field_path(settings.get("title_field", "title"), "title_field", allow_blank=True)
        self.text_field = _field_path(settings.get("text_field", "content"), "text_field", allow_blank=True)
        self.url_field = _field_path(settings.get("url_field", "url"), "url_field", allow_blank=True)
        self.score_field = _field_path(settings.get("score_field", "score"), "score_field", allow_blank=True)
        self.auth_env = str(settings.get("auth_env", _DEFAULT_AUTH_ENV)).strip()
        self.auth_header = str(settings.get("auth_header", "Authorization")).strip()
        self.auth_scheme = str(settings.get("auth_scheme", "Bearer")).strip()
        if self.auth_env and not _ENV_NAME.fullmatch(self.auth_env):
            raise ProviderInputError("auth_env must be an environment variable name or empty to disable auth.")
        if not _HEADER_NAME.fullmatch(self.auth_header):
            raise ProviderInputError("auth_header must be a safe HTTP header name.")
        if self.auth_scheme and not _TOKEN_NAME.fullmatch(self.auth_scheme):
            raise ProviderInputError("auth_scheme must contain only header token characters or be empty.")

    @staticmethod
    def _lookup(payload: dict[str, Any], path: tuple[str, ...], *, required: bool = False) -> Any:
        current: Any = payload
        for part in path:
            if not isinstance(current, dict) or part not in current:
                if required:
                    raise ProviderError(
                        f"Malformed custom REST response: missing path '{'.'.join(path)}'.",
                        code="MALFORMED_PROVIDER_RESPONSE",
                    )
                return None
            current = current[part]
        return current

    def execute(self, query: Query, *, limit: int, timeout_seconds: float) -> RetrievalResponse:
        url = self.endpoint
        headers = {"Accept": "application/json"}
        json_body: dict[str, Any] | None = None
        if self.method == "GET":
            params = {self.query_param: query.text, self.top_param: str(limit)}
            url = f"{url}{'&' if '?' in url else '?'}{urlencode(params)}"
        elif self.preset == "openai-compatible":
            json_body = {"model": self.model, "input": query.text, "top_k": limit}
        else:
            json_body = {self.query_field: query.text, self.top_field: limit}
        mode = "live"
        if self.fixture_responses is not None:
            mode = "fixture"
            if query.id not in self.fixture_responses:
                raise ProviderError(f"Fixture response is missing for query '{query.id}'.", code="FIXTURE_MISSING")
            raw = self.fixture_responses[query.id]
            if not isinstance(raw, dict):
                raise ProviderError("Fixture response must be a JSON object.", code="FIXTURE_INVALID")
        else:
            headers["Content-Type"] = "application/json"
            if self.auth_env:
                credential = os.environ.get(self.auth_env, "").strip()
                if not credential:
                    raise ProviderError(
                        f"No custom REST credential found in environment variable {self.auth_env}.",
                        code="PROVIDER_AUTH_REQUIRED",
                    )
                headers[self.auth_header] = f"{self.auth_scheme} {credential}" if self.auth_scheme else credential
            response = self.transport.request(
                self.method, url, headers=headers, json_body=json_body, timeout=timeout_seconds
            )
            if not 200 <= response.status < 300:
                raise map_http_error(response, provider="Custom REST provider")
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
            cost=CostObservation(amount=None, basis="unknown", note="Custom REST service costs are not known or estimated."),
            diagnostics={
                "execution_mode": mode,
                "request_preset": self.preset,
                "method": self.method,
                "returned_hits": len(hits),
                "provider_order_preserved": True,
                "metadata_filters_applied": False,
            },
        )

    def _normalize(self, raw: dict[str, Any], *, query_id: str, limit: int) -> list[RetrievedHit]:
        items = self._lookup(raw, self.items_path, required=True)
        if not isinstance(items, list):
            raise ProviderError("Malformed custom REST response: mapped items path is not an array.", code="MALFORMED_PROVIDER_RESPONSE")
        resolver = self.resolver or DocumentResolver([])
        hits: list[RetrievedHit] = []
        for position, item in enumerate(items[:limit], start=1):
            if not isinstance(item, dict):
                raise ProviderError("Malformed custom REST response: result item is not an object.", code="MALFORMED_PROVIDER_RESPONSE")
            raw_id = self._lookup(item, self.id_field, required=True)
            if not isinstance(raw_id, (str, int)) or isinstance(raw_id, bool) or not str(raw_id).strip():
                raise ProviderError("Malformed custom REST response: mapped id is missing or invalid.", code="MALFORMED_PROVIDER_RESPONSE")
            raw_id = str(raw_id)
            url = self._lookup(item, self.url_field) if self.url_field else None
            url = url if isinstance(url, str) and url.strip() else None
            resolution = resolver.resolve(candidates=[url, raw_id])
            raw_score = self._lookup(item, self.score_field) if self.score_field else None
            score = (
                float(raw_score)
                if isinstance(raw_score, (int, float)) and not isinstance(raw_score, bool)
                and math.isfinite(float(raw_score))
                else None
            )
            title = self._lookup(item, self.title_field) if self.title_field else None
            text = self._lookup(item, self.text_field) if self.text_field else None
            hits.append(
                RetrievedHit(
                    rank=position,
                    document_id=resolution.document_id if resolution else None,
                    title=clean_display_text(title, limit=500).strip(),
                    text=clean_display_text(text, limit=20_000).strip(),
                    source_url=url,
                    score=score,
                    score_kind="provider_score" if score is not None else "none",
                    metadata={"resolve_method": resolution.method if resolution else None},
                    native_ids={"id": raw_id},
                )
            )
        return hits

"""Shared transport/error helpers for Microsoft retrieval adapters."""

from __future__ import annotations

import os
import re
from typing import Any

from ..errors import ProviderAuthError, ProviderError, ProviderInputError, ProviderRateLimitError
from .http import HttpResponse, parse_retry_after, safe_error_message

_HIGHLIGHT_TAG = re.compile(r"</?(?:b|strong|em|i|mark|span|u)\b[^>]*>", re.IGNORECASE)
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def resolve_token(env_name: str) -> str | None:
    value = os.environ.get(env_name)
    if value and value.strip():
        return value.strip()
    # Optional OS-keychain lookup. Never fall back to a plaintext file.
    try:
        from ..auth import load_tokens_from_keyring

        provider = "workiq" if "WORKIQ" in env_name.upper() else "graph"
        tokens = load_tokens_from_keyring(provider)
        token = tokens.get("access_token") if tokens else None
        return token.strip() if isinstance(token, str) and token.strip() else None
    except Exception:
        return None


def map_http_error(response: HttpResponse, *, provider: str) -> ProviderError:
    detail = safe_error_message(response.body)
    suffix = f" Provider message: {detail}" if detail else ""
    if response.status in {401, 403}:
        return ProviderAuthError(
            f"{provider} rejected the request with HTTP {response.status}. Check token audience, delegated permissions, "
            f"admin consent, and tenant policy. Policy denials are not retried automatically.{suffix}",
            http_status=response.status,
        )
    if response.status == 429:
        return ProviderRateLimitError(
            f"{provider} throttled the request (HTTP 429). Retry-After is honored before a bounded retry.{suffix}",
            retry_after_seconds=parse_retry_after(response.headers),
        )
    if 500 <= response.status <= 599:
        return ProviderError(
            f"{provider} returned a transient server error (HTTP {response.status}).{suffix}",
            code="PROVIDER_UNAVAILABLE",
            retryable=True,
            http_status=response.status,
        )
    if 400 <= response.status <= 499:
        return ProviderInputError(
            f"{provider} rejected the request with HTTP {response.status}.{suffix}",
            code="PROVIDER_REQUEST_REJECTED",
        )
    return ProviderError(
        f"{provider} returned an unexpected HTTP status {response.status}.{suffix}",
        code="PROVIDER_HTTP_ERROR",
        retryable=False,
        http_status=response.status,
    )


def clean_display_text(value: Any, *, limit: int = 20_000) -> str:
    """Remove provider highlight markup for display without treating it as active HTML."""

    if value is None:
        return ""
    text = str(value)
    text = _HIGHLIGHT_TAG.sub("", text)
    text = _CONTROL_CHARS.sub("", text)
    return text[:limit]


def ensure_dict(value: Any, *, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ProviderError(f"Malformed provider response: expected {label} to be an object.", code="MALFORMED_PROVIDER_RESPONSE")
    return value

"""Small HTTP transport seam so live adapters can be tested without network I/O."""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any, Protocol

from ..errors import ProviderError

MAX_HTTP_RESPONSE_BYTES = 16 * 1024 * 1024

_AUTH_SCHEME_PATTERN = re.compile(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{8,}")
_SECRET_KEYS = (
    r"access[_-]?token|refresh[_-]?token|id[_-]?token|client[_-]?secret|"
    r"api[_-]?key|x-api-key|password|passwd|secret|authorization|proxy-authorization"
)
_QUOTED_SECRET_PATTERN = re.compile(
    rf"(?i)\b({_SECRET_KEYS})\b(\s*[:=]\s*)([\"'])([^\"']+)\3"
)
_LABELED_SECRET_PATTERN = re.compile(
    rf"(?i)\b({_SECRET_KEYS})\b"
    r"(\s*[:=]\s*)([\"']?)([^\s\"',;}]+)"
)


def redact_sensitive_text(value: str) -> str:
    """Remove bearer credentials and labeled secret values from free-form text."""

    value = _AUTH_SCHEME_PATTERN.sub(lambda match: f"{match.group(1)} [REDACTED]", value)
    value = _QUOTED_SECRET_PATTERN.sub(
        lambda match: f"{match.group(1)}{match.group(2)}{match.group(3)}[REDACTED]{match.group(3)}",
        value,
    )
    return _LABELED_SECRET_PATTERN.sub(
        lambda match: f"{match.group(1)}{match.group(2)}{match.group(3)}[REDACTED]", value
    )


@dataclass
class HttpResponse:
    status: int
    headers: dict[str, str] = field(default_factory=dict)
    body: bytes = b""

    def json(self) -> dict[str, Any]:
        try:
            value = json.loads(self.body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderError(
                f"Provider returned a non-JSON response ({len(self.body)} bytes).",
                code="MALFORMED_PROVIDER_RESPONSE",
                retryable=False,
            ) from exc
        if not isinstance(value, dict):
            raise ProviderError(
                "Provider returned a JSON value that is not an object.",
                code="MALFORMED_PROVIDER_RESPONSE",
                retryable=False,
            )
        return value


class HttpTransport(Protocol):
    def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        form_body: dict[str, str] | None = None,
        timeout: float = 30.0,
    ) -> HttpResponse: ...


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject redirects so a bearer header is never replayed to another URL."""

    def redirect_request(
        self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str
    ) -> None:
        return None


def _read_bounded_response(
    stream: Any,
    *,
    deadline: float,
    max_bytes: int = MAX_HTTP_RESPONSE_BYTES,
) -> bytes:
    """Read a response body with a total deadline and hard byte ceiling."""

    chunks: list[bytes] = []
    total = 0
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ProviderError(
                "Provider response exceeded the total request timeout while streaming its body.",
                code="NETWORK_ERROR",
                retryable=True,
            )
        _set_stream_timeout(stream, remaining)
        chunk = stream.read(min(65_536, max_bytes - total + 1))
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise ProviderError(
                f"Provider response body exceeds the {max_bytes}-byte safety limit.",
                code="RESPONSE_TOO_LARGE",
                retryable=False,
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _set_stream_timeout(stream: Any, remaining: float) -> None:
    """Best-effort socket deadline so a slow body cannot outlive the request budget."""

    fp = getattr(stream, "fp", None)
    raw = getattr(fp, "raw", None)
    for candidate in (stream, fp, raw):
        sock = getattr(candidate, "_sock", None)
        if sock is not None and hasattr(sock, "settimeout"):
            with suppress(OSError):
                sock.settimeout(max(0.001, remaining))
            return


class UrllibTransport:
    """Standard-library HTTPS transport with no retry logic (runner owns retries)."""

    def __init__(self, user_agent: str = "copilot-rag-benchmark/0.1.0") -> None:
        self.user_agent = user_agent

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        form_body: dict[str, str] | None = None,
        timeout: float = 30.0,
    ) -> HttpResponse:
        request_headers = {"User-Agent": self.user_agent, **(headers or {})}
        data: bytes | None = None
        if json_body is not None:
            data = json.dumps(json_body, ensure_ascii=False).encode("utf-8")
            request_headers.setdefault("Content-Type", "application/json")
        elif form_body is not None:
            data = urllib.parse.urlencode(form_body).encode("utf-8")
            request_headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
        request = urllib.request.Request(url, data=data, headers=request_headers, method=method)
        deadline = time.monotonic() + timeout
        try:
            # Never follow redirects: urllib may forward Authorization to the new URL, outside the validated endpoint.
            opener = urllib.request.build_opener(_NoRedirectHandler())
            with opener.open(request, timeout=timeout) as response:  # noqa: S310 - fixed HTTPS endpoints
                length_header = response.headers.get("Content-Length")
                if length_header and length_header.isdigit() and int(length_header) > MAX_HTTP_RESPONSE_BYTES:
                    raise ProviderError(
                        f"Provider response declares {length_header} bytes, exceeding the "
                        f"{MAX_HTTP_RESPONSE_BYTES}-byte safety limit.",
                        code="RESPONSE_TOO_LARGE",
                        retryable=False,
                    )
                return HttpResponse(
                    status=int(response.status),
                    headers={key.lower(): value for key, value in response.headers.items()},
                    body=_read_bounded_response(response, deadline=deadline),
                )
        except urllib.error.HTTPError as exc:
            try:
                body = _read_bounded_response(exc, deadline=deadline)
            except (TimeoutError, OSError):
                # The status line is already a complete provider response. A reset
                # while reading an optional error body must not turn it into an
                # unwrapped socket exception or lose the HTTP error classification.
                body = b""
            return HttpResponse(
                status=int(exc.code),
                headers={key.lower(): value for key, value in (exc.headers.items() if exc.headers else [])},
                body=body,
            )
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ProviderError(
                f"Network request failed before a provider response was received: {type(exc).__name__}",
                code="NETWORK_ERROR",
                retryable=True,
            ) from exc


def parse_retry_after(headers: dict[str, str]) -> float | None:
    raw = headers.get("retry-after") or headers.get("Retry-After")
    if raw is None:
        return None
    try:
        return max(0.0, float(raw))
    except ValueError:
        pass
    try:
        retry_at = parsedate_to_datetime(raw)
    except (TypeError, ValueError, OverflowError):
        return None
    if retry_at.tzinfo is None:
        retry_at = retry_at.replace(tzinfo=UTC)
    return max(0.0, (retry_at - datetime.now(UTC)).total_seconds())


def safe_error_message(body: bytes) -> str:
    """Extract a short error message without echoing arbitrary response bodies."""

    try:
        parsed = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return ""
    if isinstance(parsed, dict):
        error = parsed.get("error")
        if isinstance(error, dict):
            message = error.get("message")
            if isinstance(message, str):
                return redact_sensitive_text(message)[:300]
        message = parsed.get("message")
        if isinstance(message, str):
            return redact_sensitive_text(message)[:300]
    return ""


def require_success(
    response: HttpResponse,
    *,
    provider: str,
    error_mapper: Any,
) -> dict[str, Any]:
    """Parse a response or delegate to an adapter-specific error mapper."""

    if 200 <= response.status < 300:
        return response.json()
    raise error_mapper(response)

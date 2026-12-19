"""Small HTTP transport seam so live adapters can be tested without network I/O."""

from __future__ import annotations

import http.client
import json
import os
import re
import socket
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import suppress
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any, Protocol

from ..cancellation import current_cancellation
from ..errors import ProviderError

MAX_HTTP_RESPONSE_BYTES = 16 * 1024 * 1024


@dataclass
class _RequestControl:
    """Per-request watchdog state; timers and cancellation hooks are released after the read."""

    deadline: float
    timers: list[threading.Timer] = field(default_factory=list)
    unregisters: list[Any] = field(default_factory=list)

    def remaining(self) -> float:
        return self.deadline - time.monotonic()


_CURRENT_CONTROL: ContextVar[_RequestControl | None] = ContextVar(
    "rab_http_request_control", default=None
)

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


def _abort_socket(sock: socket.socket) -> None:
    """Interrupt a blocking connect/read by shutting down and closing its socket."""

    with suppress(OSError):
        sock.shutdown(socket.SHUT_RDWR)
    with suppress(OSError):
        sock.close()


def _abort_response_fd(response: Any, fd: int) -> None:
    """Wake a blocked body read by shutting down a duplicate of its descriptor."""

    with suppress(OSError):
        duplicate = socket.socket(fileno=os.dup(fd))
        try:
            duplicate.shutdown(socket.SHUT_RDWR)
        finally:
            duplicate.close()
    with suppress(Exception):
        response.close()


class _DeadlineConnectionMixin:
    """Arm an absolute request watchdog after the socket exists.

    ``urllib``'s timeout applies per socket operation and does not prevent a
    slow header drip. The watchdog closes the socket at the absolute deadline,
    and the cancellation token closes it immediately when a run is cancelled.
    """

    _arm_sock: socket.socket | None = None

    def connect(self) -> None:
        control = _CURRENT_CONTROL.get()
        token = current_cancellation()
        if control is not None and token is not None:
            original_create = self._create_connection  # type: ignore[attr-defined]

            def cancellable_create_connection(
                address: tuple[str, int],
                timeout: float | None = None,
                source_address: Any = None,
            ) -> socket.socket:
                host, port = address
                errors: list[OSError] = []
                for af, socktype, proto, _canonname, sa in socket.getaddrinfo(
                    host, port, 0, socket.SOCK_STREAM
                ):
                    sock: socket.socket | None = None
                    try:
                        sock = socket.socket(af, socktype, proto)
                        if timeout is not None:
                            sock.settimeout(timeout)
                        if source_address:
                            sock.bind(source_address)
                        control.unregisters.append(
                            token.register(lambda bound=sock: _abort_socket(bound))
                        )
                        if token.cancelled:
                            raise OSError("socket closed by cancellation during connect")
                        sock.connect(sa)
                        return sock
                    except OSError as exc:
                        errors.append(exc)
                        if sock is not None:
                            sock.close()
                if errors:
                    raise errors[0]
                raise OSError("getaddrinfo returned no addresses")

            self._create_connection = cancellable_create_connection  # type: ignore[attr-defined]
            try:
                super().connect()  # type: ignore[misc]
            finally:
                self._create_connection = original_create  # type: ignore[attr-defined]
        else:
            super().connect()  # type: ignore[misc]
        sock = getattr(self, "_arm_sock", None) or getattr(self, "sock", None)
        if control is None or sock is None:
            return
        remaining = control.remaining()
        if remaining <= 0:
            _abort_socket(sock)
            raise TimeoutError("Request deadline expired before the connection was ready.")
        sock.settimeout(max(0.001, remaining))
        timer = threading.Timer(remaining, _abort_socket, args=(sock,))
        timer.daemon = True
        control.timers.append(timer)
        timer.start()
        token = current_cancellation()
        if token is not None:
            control.unregisters.append(token.register(lambda bound=sock: _abort_socket(bound)))

    def getresponse(self) -> http.client.HTTPResponse:
        control = _CURRENT_CONTROL.get()
        sock = getattr(self, "sock", None) or getattr(self, "_arm_sock", None)
        if control is not None and sock is not None:
            remaining = control.remaining()
            if remaining <= 0:
                _abort_socket(sock)
                raise TimeoutError("Request deadline expired before response headers completed.")
            sock.settimeout(max(0.001, remaining))
        return super().getresponse()  # type: ignore[misc]


class _DeadlineHTTPConnection(_DeadlineConnectionMixin, http.client.HTTPConnection):
    pass


class _DeadlineHTTPSConnection(_DeadlineConnectionMixin, http.client.HTTPSConnection):
    pass


class _DeadlineHTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, req: urllib.request.Request) -> Any:
        return self.do_open(_DeadlineHTTPConnection, req)


class _DeadlineHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req: urllib.request.Request) -> Any:
        return self.do_open(_DeadlineHTTPSConnection, req, context=self._context)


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
        token = current_cancellation()
        if token is not None and token.cancelled:
            raise ProviderError(
                "Provider request was cancelled before a complete response was received.",
                code="REQUEST_CANCELLED",
                retryable=False,
            )
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ProviderError(
                "Provider response exceeded the total request timeout while streaming its body.",
                code="NETWORK_ERROR",
                retryable=True,
            )
        _set_stream_timeout(stream, remaining)
        chunk = stream.read(min(65_536, max_bytes - total + 1))
        if token is not None and token.cancelled:
            raise ProviderError(
                "Provider request was cancelled before a complete response was received.",
                code="REQUEST_CANCELLED",
                retryable=False,
            )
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
        control = _RequestControl(deadline=deadline)
        control_token = _CURRENT_CONTROL.set(control)
        token = current_cancellation()

        def _cancelled() -> ProviderError:
            return ProviderError(
                "Provider request was cancelled before a complete response was received.",
                code="REQUEST_CANCELLED",
                retryable=False,
            )

        if token is not None and token.cancelled:
            _CURRENT_CONTROL.reset(control_token)
            raise _cancelled()
        try:
            # Never follow redirects: urllib may forward Authorization to the new URL, outside the validated endpoint.
            opener = urllib.request.build_opener(
                _NoRedirectHandler(),
                _DeadlineHTTPHandler(),
                _DeadlineHTTPSHandler(),
            )
            with opener.open(request, timeout=timeout) as response:  # noqa: S310 - fixed HTTPS endpoints
                if token is not None:
                    # urllib detaches its connection socket from the
                    # HTTPConnection after headers; shut down a duplicate of the
                    # response descriptor so a blocked body read wakes promptly.
                    # Do not also register response.close: it can block on the
                    # buffered reader lock while the request thread is in read().
                    try:
                        response_fd = response.fileno()
                    except (AttributeError, OSError, ValueError):
                        response_fd = -1
                    if isinstance(response_fd, int) and response_fd >= 0:
                        control.unregisters.append(
                            token.register(
                                lambda bound_fd=response_fd, bound_response=response: _abort_response_fd(
                                    bound_response, bound_fd
                                )
                            )
                        )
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
            if token is not None and token.cancelled:
                raise _cancelled() from exc
            if token is not None:
                try:
                    error_fd = exc.fp.fileno() if exc.fp is not None else -1
                except (AttributeError, OSError, ValueError):
                    error_fd = -1
                if isinstance(error_fd, int) and error_fd >= 0:
                    control.unregisters.append(
                        token.register(
                            lambda bound_fd=error_fd, bound_error=exc: _abort_response_fd(bound_error, bound_fd)
                        )
                    )
                else:
                    control.unregisters.append(token.register(exc.close))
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
        except ProviderError:
            if token is not None and token.cancelled:
                raise _cancelled() from None
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if token is not None and token.cancelled:
                raise _cancelled() from exc
            if control.remaining() <= 0:
                raise ProviderError(
                    "Provider request exceeded the total request timeout before the response completed.",
                    code="NETWORK_ERROR",
                    retryable=True,
                ) from exc
            raise ProviderError(
                f"Network request failed before a provider response was received: {type(exc).__name__}",
                code="NETWORK_ERROR",
                retryable=True,
            ) from exc
        finally:
            for timer in control.timers:
                timer.cancel()
            for unregister in control.unregisters:
                with suppress(Exception):
                    unregister()
            _CURRENT_CONTROL.reset(control_token)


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

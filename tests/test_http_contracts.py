"""No-network HTTP transport boundary contracts for bounded responses and error mapping."""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from copilot_rag_benchmark.errors import ProviderAuthError, ProviderError
from copilot_rag_benchmark.providers.http import (
    MAX_HTTP_RESPONSE_BYTES,
    HttpResponse,
    UrllibTransport,
    _read_bounded_response,
    parse_retry_after,
    require_success,
    safe_error_message,
)


class _FakeResponse:
    def __init__(self, *, body: bytes = b'{"ok":true}', headers: dict[str, str] | None = None, status: int = 200) -> None:
        self.status = status
        self.headers = headers or {}
        self._body = body
        self.read_calls = 0
        self.request: Any = None
        self.timeout: float | None = None

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *args: Any) -> None:
        return None

    def read(self, _size: int) -> bytes:
        self.read_calls += 1
        body, self._body = self._body, b""
        return body


class _Opener:
    def __init__(self, response: _FakeResponse | None = None, error: BaseException | None = None) -> None:
        self.response = response
        self.error = error
        self.requests: list[Any] = []
        self.timeouts: list[float] = []

    def open(self, request: Any, timeout: float) -> Any:
        self.requests.append(request)
        self.timeouts.append(timeout)
        if self.error is not None:
            raise self.error
        assert self.response is not None
        return self.response


def test_form_body_encoding_header_injection_and_response_headers_are_lowercased(monkeypatch) -> None:
    import urllib.request

    response = _FakeResponse(headers={"Content-Length": "11", "X-Test": "yes"}, body=b'{"ok":true}')
    opener = _Opener(response)
    monkeypatch.setattr(urllib.request, "build_opener", lambda *_args: opener)
    result = UrllibTransport().request(
        "POST", "https://provider.example/token", form_body={"client_id": "x y", "code": "a+b"}, timeout=4.5
    )
    assert result.status == 200 and result.headers["x-test"] == "yes"
    assert opener.requests[0].data == b"client_id=x+y&code=a%2Bb"
    assert opener.requests[0].get_header("Content-type") == "application/x-www-form-urlencoded"
    assert opener.timeouts == [4.5]


def test_declared_oversize_content_length_is_refused_before_body_read(monkeypatch) -> None:
    import urllib.request

    response = _FakeResponse(headers={"Content-Length": str(MAX_HTTP_RESPONSE_BYTES + 1)})
    opener = _Opener(response)
    monkeypatch.setattr(urllib.request, "build_opener", lambda *_args: opener)
    with pytest.raises(ProviderError) as error:
        UrllibTransport().request("GET", "https://provider.example/data")
    assert error.value.code == "RESPONSE_TOO_LARGE" and error.value.retryable is False
    assert response.read_calls == 0


def test_request_network_error_and_body_timeout_are_wrapped_as_retryable_network_errors(monkeypatch) -> None:
    import urllib.request

    opener = _Opener(error=urllib.error.URLError("dns unavailable"))
    monkeypatch.setattr(urllib.request, "build_opener", lambda *_args: opener)
    with pytest.raises(ProviderError) as error:
        UrllibTransport().request("GET", "https://provider.example/data")
    assert error.value.code == "NETWORK_ERROR" and error.value.retryable is True
    assert "dns unavailable" not in str(error.value)

    class Stream:
        def read(self, _size: int) -> bytes:
            raise AssertionError("body must not be read after the total deadline")

    with pytest.raises(ProviderError) as expired:
        _read_bounded_response(Stream(), deadline=time.monotonic() - 1)
    assert expired.value.code == "NETWORK_ERROR" and expired.value.retryable is True


def test_bounded_response_stream_oversize_returns_nonretryable_error() -> None:
    class Stream:
        def read(self, _size: int) -> bytes:
            return b"12345"

    with pytest.raises(ProviderError) as error:
        _read_bounded_response(Stream(), deadline=time.monotonic() + 5, max_bytes=3)
    assert error.value.code == "RESPONSE_TOO_LARGE" and error.value.retryable is False


def test_non_object_json_retry_after_naive_date_and_safe_top_level_message() -> None:
    with pytest.raises(ProviderError) as error:
        HttpResponse(status=200, body=b"[]").json()
    assert error.value.code == "MALFORMED_PROVIDER_RESPONSE" and error.value.retryable is False
    future = datetime.now(UTC) + timedelta(seconds=30)
    raw_naive = future.strftime("%a, %d %b %Y %H:%M:%S")
    parsed = parse_retry_after({"Retry-After": raw_naive})
    assert parsed is not None and parsed > 0
    message = safe_error_message(b'{"message":"Authorization: Bearer top-secret-token-value was rejected"}')
    assert "top-secret-token-value" not in message and "[REDACTED]" in message


def test_require_success_parses_2xx_and_delegates_error_mapper() -> None:
    assert require_success(HttpResponse(status=200, body=b'{"value": 1}'), provider="p", error_mapper=lambda _: ProviderAuthError("mapped")) == {"value": 1}
    response = HttpResponse(status=401, body=b"{}")

    def mapper(_: HttpResponse) -> ProviderAuthError:
        raise ProviderAuthError("mapped unauthorized")

    with pytest.raises(ProviderAuthError, match="mapped unauthorized"):
        require_success(response, provider="p", error_mapper=mapper)

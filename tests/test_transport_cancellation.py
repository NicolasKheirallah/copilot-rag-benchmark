"""Local-socket tests for absolute HTTP deadlines and cooperative cancellation."""

from __future__ import annotations

import json
import socket
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from copilot_rag_benchmark.cancellation import CancellationToken, cancellation_scope
from copilot_rag_benchmark.errors import ProviderError
from copilot_rag_benchmark.providers.http import UrllibTransport


class _SlowHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, _format: str, *_args: object) -> None:
        return

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        try:
            if self.path == "/ok":
                body = json.dumps({"ok": True}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path == "/slow-headers":
                time.sleep(5)
                self.send_response(200)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"ok")
                return
            if self.path == "/drip-headers":
                self.wfile.write(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n")
                self.wfile.flush()
                for index in range(100):
                    time.sleep(0.04)
                    self.wfile.write(f"X-Drip-{index}: y\r\n".encode())
                    self.wfile.flush()
                self.wfile.write(b"\r\nok")
                self.wfile.flush()
                return
            if self.path == "/slow-body":
                self.send_response(200)
                self.send_header("Content-Length", "50")
                self.end_headers()
                self.wfile.write(b"x")
                self.wfile.flush()
                time.sleep(5)
                return
            if self.path == "/slow-error-body":
                self.send_response(429)
                self.send_header("Content-Length", "50")
                self.end_headers()
                self.wfile.write(b"x")
                self.wfile.flush()
                time.sleep(5)
                return
        except (BrokenPipeError, ConnectionResetError, OSError):
            return


@contextmanager
def _server_url() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _SlowHandler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()


def test_normal_loopback_json_response_still_streams() -> None:
    with _server_url() as base:
        response = UrllibTransport().request("GET", f"{base}/ok", timeout=2.0)
    assert response.status == 200
    assert response.json() == {"ok": True}


@pytest.mark.parametrize("path", ["/slow-headers", "/slow-body"])
def test_cancellation_aborts_in_flight_headers_or_body(path: str) -> None:
    token = CancellationToken()

    def cancel_later() -> None:
        time.sleep(0.15)
        token.cancel()

    with _server_url() as base:
        threading.Thread(target=cancel_later, daemon=True).start()
        started = time.monotonic()
        with cancellation_scope(token), pytest.raises(ProviderError) as exc:
            UrllibTransport().request("GET", f"{base}{path}", timeout=5.0)
        elapsed = time.monotonic() - started
    assert exc.value.code == "REQUEST_CANCELLED"
    assert exc.value.retryable is False
    assert elapsed < 1.5, f"cancellation did not interrupt blocking call ({elapsed:.2f}s)"


@pytest.mark.parametrize("path", ["/drip-headers", "/slow-body"])
def test_absolute_deadline_closes_slow_headers_or_slow_body(path: str) -> None:
    with _server_url() as base:
        started = time.monotonic()
        with pytest.raises(ProviderError) as exc:
            UrllibTransport().request("GET", f"{base}{path}", timeout=0.35)
        elapsed = time.monotonic() - started
    assert exc.value.code == "NETWORK_ERROR"
    assert exc.value.retryable is True
    assert elapsed < 1.5, f"request exceeded absolute deadline ({elapsed:.2f}s)"


def test_cancelled_token_prevents_request_before_any_socket_work() -> None:
    token = CancellationToken()
    token.cancel()
    with cancellation_scope(token), pytest.raises(ProviderError) as exc:
        UrllibTransport().request("GET", "http://127.0.0.1:1/never-contacted", timeout=1.0)
    assert exc.value.code == "REQUEST_CANCELLED"


def test_cancellation_callbacks_run_once_and_unregister_is_idempotent() -> None:
    token = CancellationToken()
    calls: list[str] = []
    unregister = token.register(lambda: calls.append("first"))
    token.register(lambda: calls.append("second"))
    unregister()
    unregister()
    token.cancel()
    token.cancel()
    assert calls == ["second"]
    assert token.cancelled
    late: list[str] = []
    token.register(lambda: late.append("late"))
    assert late == ["late"]


def test_cancellation_aborts_in_flight_error_response_body() -> None:
    token = CancellationToken()

    def cancel_later() -> None:
        time.sleep(0.15)
        token.cancel()

    with _server_url() as base:
        threading.Thread(target=cancel_later, daemon=True).start()
        started = time.monotonic()
        with cancellation_scope(token), pytest.raises(ProviderError) as exc:
            UrllibTransport().request("GET", f"{base}/slow-error-body", timeout=5.0)
        elapsed = time.monotonic() - started
    assert exc.value.code == "REQUEST_CANCELLED"
    assert exc.value.retryable is False
    assert elapsed < 1.5, f"error-body cancellation did not interrupt blocking call ({elapsed:.2f}s)"


def test_cancellation_interrupts_blocked_tcp_connect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = CancellationToken()
    connect_started = threading.Event()

    def blocked_connect(self: socket.socket, _address: object) -> None:
        connect_started.set()
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            if self.fileno() == -1:
                raise OSError("socket closed by cancellation during connect")
            time.sleep(0.005)
        raise TimeoutError("simulated blocked TCP connect")

    monkeypatch.setattr(socket.socket, "connect", blocked_connect)

    def cancel_later() -> None:
        assert connect_started.wait(2.0)
        token.cancel()

    thread = threading.Thread(target=cancel_later, daemon=True)
    thread.start()
    started = time.monotonic()
    with cancellation_scope(token), pytest.raises(ProviderError) as exc:
        UrllibTransport().request("GET", "http://127.0.0.1:9/slow-connect", timeout=5.0)
    elapsed = time.monotonic() - started
    thread.join(timeout=2.0)
    assert exc.value.code == "REQUEST_CANCELLED"
    assert exc.value.retryable is False
    assert elapsed < 1.5, f"connect cancellation did not interrupt blocking call ({elapsed:.2f}s)"

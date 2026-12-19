"""Regression tests from the independent security/trust-boundary review."""

from __future__ import annotations

import http.client
import json
import socket
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, urlsplit

import pytest

from copilot_rag_benchmark import auth
from copilot_rag_benchmark.api import RAGBenchmarkHTTPServer
from copilot_rag_benchmark.comparability import collect_filter_errors
from copilot_rag_benchmark.errors import ConfigError, InvalidFilterError, ProviderError
from copilot_rag_benchmark.models import Query
from copilot_rag_benchmark.providers import create_provider, default_provider_config
from copilot_rag_benchmark.providers.graph_search import build_graph_query_string
from copilot_rag_benchmark.providers.http import HttpResponse
from copilot_rag_benchmark.providers.resolver import DocumentResolver
from copilot_rag_benchmark.providers.workiq import (
    WORKIQ_PAYLOAD_KEY,
    normalize_workiq_tool_result,
)
from copilot_rag_benchmark.workspace import Workspace


@pytest.mark.parametrize(
    "payload",
    [
        "x) OR (IsDocument:true) OR (x",
        'x" OR Author:"Alice',
        "x\nOR IsDocument:true",
        "x\\ OR y",
        "travel AND policy",
        "travel or policy",
        "employee NOT policy",
    ],
)
def test_graph_filtered_query_text_cannot_escape_the_filter_group(payload: str) -> None:
    with pytest.raises(InvalidFilterError) as exc:
        build_graph_query_string(payload, {"author": "Alice"})
    assert exc.value.code == "UNSAFE_GRAPH_FILTER_QUERY"
    assert "refused" in exc.value.message


def test_graph_safe_filtered_query_is_wrapped_and_unsafe_text_is_blocked_before_transport(
    workspace: Workspace, bundle
) -> None:
    assert build_graph_query_string("travel policy", {"author": "Alice"}) == '(travel policy) AND (Author:"Alice")'

    class NoCallTransport:
        calls = 0

        def request(self, *args: Any, **kwargs: Any) -> HttpResponse:
            NoCallTransport.calls += 1
            raise AssertionError("unsafe query text must not reach the transport")

    transport = NoCallTransport()
    provider = create_provider(
        default_provider_config("graph-search"),
        workspace=workspace,
        bundle=bundle,
        transport=transport,
    )
    crafted = Query(
        id="q-crafted",
        text="x) OR (IsDocument:true) OR (x",
        filters={"author": "Alice"},
    )
    with pytest.raises(InvalidFilterError) as exc:
        provider.query(crafted, limit=5, timeout_seconds=2.0)
    assert exc.value.code == "UNSAFE_GRAPH_FILTER_QUERY"
    assert NoCallTransport.calls == 0


def test_graph_unsafe_filtered_query_is_reported_at_preflight(workspace: Workspace, bundle) -> None:
    provider = create_provider(
        default_provider_config("graph-search"),
        workspace=workspace,
        bundle=bundle,
    )
    unsafe_query = bundle.queries[0].model_copy(
        update={"text": "x) OR (IsDocument:true) OR (x", "filters": {"author": "Alice"}}
    )
    unsafe_bundle = bundle.model_copy(update={"queries": [unsafe_query]})
    errors = collect_filter_errors([provider], unsafe_bundle)
    assert "graph-search" in errors
    assert any("UNSAFE_GRAPH_FILTER_QUERY" in message for message in errors["graph-search"])


def test_workiq_error_message_redacts_bearer_like_secrets(bundle) -> None:
    result = {
        "isError": False,
        "structuredContent": {
            WORKIQ_PAYLOAD_KEY: {
                "stoppedReason": "policy_denied",
                "errorCode": "policyDenied",
                "error": {
                    "message": "Authorization failed (Bearer super-secret-token-12345678); api_key=abc123"
                },
            }
        },
    }
    with pytest.raises(ProviderError) as exc:
        normalize_workiq_tool_result(
            result,
            provider_id="workiq",
            query_id="q",
            limit=5,
            resolver=DocumentResolver(bundle.documents),
        )
    assert exc.value.code == "WORKIQ_RETRIEVAL_NOT_COMPLETED"
    assert "super-secret-token-12345678" not in exc.value.message
    assert "abc123" not in exc.value.message
    assert "Bearer [REDACTED]" in exc.value.message
    assert "[REDACTED]" in exc.value.message


class TokenTransport:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def request(self, method: str, url: str, **kwargs: Any) -> HttpResponse:
        self.calls.append({"method": method, "url": url, **kwargs})
        return HttpResponse(
            status=200,
            body=json.dumps(
                {
                    "access_token": "synthetic-access-token",
                    "refresh_token": "synthetic-refresh-token",
                    "token_type": "Bearer",
                    "expires_in": 3600,
                }
            ).encode(),
        )


def test_login_with_pkce_ignores_wrong_state_callback_and_accepts_the_matching_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The full loopback flow must ignore a stray callback and still finish.

    This also protects the class-level callback handoff from being turned into
    an instance attribute (which would make the real login loop time out).
    """

    observed: dict[str, Any] = {}
    transport = TokenTransport()

    def fake_open(url: str, new: int = 0, autoraise: bool = True) -> bool:
        parsed = parse_qs(urlsplit(url).query)
        redirect_uri = parsed["redirect_uri"][0]
        state = parsed["state"][0]

        def send_callbacks() -> None:
            time.sleep(0.1)
            # A stray/wrong-state callback must neither terminate the flow nor
            # be captured as the authorization response.
            try:
                urllib.request.urlopen(
                    redirect_uri + "?error=access_denied&state=wrong", timeout=5
                ).read()
            except urllib.error.HTTPError as error:
                observed["wrong_state_status"] = error.code
                error.read()
            try:
                with urllib.request.urlopen(
                    redirect_uri + "?code=test-code&state=" + quote(state), timeout=5
                ) as response:
                    observed["valid_status"] = response.status
                    response.read()
            except Exception as error:  # captured below via the login result
                observed["valid_error"] = repr(error)

        thread = threading.Thread(target=send_callbacks, daemon=True)
        thread.start()
        observed["callback_thread"] = thread
        return True

    monkeypatch.setattr(auth.webbrowser, "open", fake_open)
    tokens = auth.login_with_pkce(
        tenant_id="11111111-2222-3333-4444-555555555555",
        client_id="public-client",
        scopes=auth.scopes_for("graph", "sharepoint"),
        open_browser=True,
        timeout_seconds=5,
        transport=transport,
    )
    observed["callback_thread"].join(timeout=5)
    assert observed.get("wrong_state_status") == 400
    assert observed.get("valid_status") == 200
    assert tokens["access_token"] == "synthetic-access-token"
    assert len(transport.calls) == 1
    assert transport.calls[0]["form_body"]["code"] == "test-code"


def test_login_with_pkce_supports_a_fixed_redirect_port(monkeypatch: pytest.MonkeyPatch) -> None:
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    observed: dict[str, Any] = {}

    def fake_exchange(**kwargs: Any) -> dict[str, Any]:
        observed["redirect_uri"] = kwargs["redirect_uri"]
        return {"access_token": "synthetic-fixed-port-token"}

    def fake_open(url: str, new: int = 0, autoraise: bool = True) -> bool:
        query = parse_qs(urlsplit(url).query)
        redirect_uri = query["redirect_uri"][0]
        state = query["state"][0]
        assert redirect_uri == f"http://127.0.0.1:{port}/callback"

        def callback() -> None:
            time.sleep(0.1)
            with urllib.request.urlopen(redirect_uri + "?code=fixed-code&state=" + quote(state), timeout=5) as response:
                observed["callback_status"] = response.status
                response.read()

        thread = threading.Thread(target=callback, daemon=True)
        thread.start()
        observed["thread"] = thread
        return True

    monkeypatch.setattr(auth.webbrowser, "open", fake_open)
    monkeypatch.setattr(auth, "exchange_authorization_code", fake_exchange)
    tokens = auth.login_with_pkce(
        tenant_id="11111111-2222-3333-4444-555555555555",
        client_id="public-client",
        scopes=auth.scopes_for("graph", "sharepoint"),
        timeout_seconds=5,
        redirect_port=port,
    )
    observed["thread"].join(timeout=5)
    assert tokens["access_token"] == "synthetic-fixed-port-token"
    assert observed["redirect_uri"] == f"http://127.0.0.1:{port}/callback"
    assert observed["callback_status"] == 200
    with pytest.raises(ConfigError, match="redirect_port"):
        auth.login_with_pkce(
            tenant_id="11111111-2222-3333-4444-555555555555",
            client_id="public-client",
            scopes=auth.scopes_for("graph", "sharepoint"),
            redirect_port=70000,
        )


@pytest.fixture
def static_server(tmp_path: Path, workspace: Workspace):
    ui_dir = tmp_path / "review-ui"
    ui_dir.mkdir()
    (ui_dir / "index.html").write_text(
        "<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Review UI</title></head>"
        "<body><main>Review UI shell</main></body></html>",
        encoding="utf-8",
    )
    # A non-index HTML file exercises CSP selection independent of filename.
    (ui_dir / "extra.HTML").write_text(
        "<!doctype html><html lang='en'><head><title>Extra</title></head><body>extra</body></html>",
        encoding="utf-8",
    )
    server = RAGBenchmarkHTTPServer(("127.0.0.1", 0), workspace=workspace, token="review-token", ui_dir=ui_dir)
    thread = threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True
    )
    thread.start()
    try:
        yield int(server.server_address[1]), ui_dir
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def request_raw(port: int, path: str) -> tuple[int, dict[str, str], bytes]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        raw = response.read()
        return response.status, {key.lower(): value for key, value in response.getheaders()}, raw
    finally:
        connection.close()


def test_every_html_response_gets_csp_including_non_index_and_case_variant(static_server) -> None:
    port, _ui_dir = static_server
    for path in ("/", "/index.html", "/extra.HTML", "/INDEX.HTML"):
        status, headers, _ = request_raw(port, path)
        if path == "/INDEX.HTML" and status == 404:
            # Case-sensitive filesystems may not resolve this alias; that is
            # safe (no HTML body without a policy). If it resolves, CSP applies.
            continue
        assert status == 200, path
        assert headers.get("content-type", "").startswith("text/html"), path
        assert "default-src 'self'" in headers.get("content-security-policy", ""), path
        assert "script-src 'self'" in headers.get("content-security-policy", ""), path
        assert headers.get("cache-control") == "no-cache", path


def test_nul_byte_in_static_path_is_a_clean_404_not_a_dropped_connection(static_server) -> None:
    port, _ui_dir = static_server
    status, _headers, body = request_raw(port, "/%00")
    assert status == 404
    assert b"NOT_FOUND" in body

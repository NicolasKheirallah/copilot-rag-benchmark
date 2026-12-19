"""No-live auth failure-path contracts for PKCE exchange, callbacks and optional keyring."""

from __future__ import annotations

import json
import sys
import types
from typing import Any

import pytest

import copilot_rag_benchmark.auth as auth
from copilot_rag_benchmark.auth import (
    exchange_authorization_code,
    load_tokens_from_keyring,
    login_with_pkce,
    save_tokens_to_keyring,
    scopes_for,
)
from copilot_rag_benchmark.errors import ConfigError, ProviderAuthError, ProviderError
from copilot_rag_benchmark.providers.http import HttpResponse


class TokenTransport:
    def __init__(self, response: HttpResponse) -> None:
        self.response = response

    def request(self, *args: Any, **kwargs: Any) -> HttpResponse:
        return self.response


def _exchange(body: bytes, status: int = 200) -> dict[str, Any]:
    return exchange_authorization_code(
        tenant_id="tenant",
        client_id="public-client",
        code="code",
        redirect_uri="http://127.0.0.1:1/callback",
        code_verifier="verifier",
        transport=TokenTransport(HttpResponse(status=status, body=body)),
    )


def test_scopes_reject_unknown_provider() -> None:
    with pytest.raises(ConfigError, match="provider must be 'graph' or 'workiq'"):
        scopes_for("other-provider")


def test_exchange_rejects_malformed_and_missing_access_token_responses() -> None:
    with pytest.raises(ProviderError) as malformed:
        _exchange(b"not-json")
    assert malformed.value.code == "MALFORMED_TOKEN_RESPONSE"
    with pytest.raises(ProviderAuthError, match="did not include an access_token"):
        _exchange(json.dumps({"token_type": "Bearer"}).encode())


class _FakeHTTPServer:
    payload: dict[str, str] | None = None
    closed = False

    def __init__(self, address: Any, handler: Any) -> None:
        self.server_address = (address[0], 34567)

    def handle_request(self) -> None:
        if self.payload is not None:
            auth._CallbackHandler.captured = dict(self.payload)

    def server_close(self) -> None:
        type(self).closed = True


def _login_patching_server(monkeypatch, payload: dict[str, str] | None):
    class Fake(_FakeHTTPServer):
        pass

    Fake.payload = payload
    monkeypatch.setattr(auth, "HTTPServer", Fake)
    monkeypatch.setattr(auth, "webbrowser", types.SimpleNamespace(open=lambda *args, **kwargs: True))
    return Fake


def test_login_timeout_and_loopback_bind_error(monkeypatch) -> None:
    _login_patching_server(monkeypatch, None)
    with pytest.raises(ProviderAuthError, match="timed out"):
        login_with_pkce(
            tenant_id="tenant", client_id="public-client", scopes=["scope"],
            timeout_seconds=0, open_browser=False,
        )
    with pytest.raises(ConfigError, match="redirect_port"):
        login_with_pkce(
            tenant_id="tenant", client_id="public-client", scopes=["scope"], redirect_port=-1,
        )

    class FailingServer:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            raise OSError("address already in use")

    monkeypatch.setattr(auth, "HTTPServer", FailingServer)
    with pytest.raises(ConfigError, match="Could not bind"):
        login_with_pkce(tenant_id="tenant", client_id="public-client", scopes=["scope"])


def test_login_callback_error_mismatch_and_missing_code(monkeypatch) -> None:
    _login_patching_server(monkeypatch, {"state": "wrong-state"})
    with pytest.raises(ProviderAuthError, match="state mismatch"):
        login_with_pkce(tenant_id="t", client_id="c", scopes=["s"], timeout_seconds=5, open_browser=False)

    _login_patching_server(monkeypatch, {"state": "__expected__", "error": "access_denied"})
    original_create = auth.create_pkce_pair
    monkeypatch.setattr(auth, "create_pkce_pair", lambda: {**original_create(), "state": "__expected__"})
    with pytest.raises(ProviderAuthError, match="Authorization endpoint returned an error"):
        login_with_pkce(tenant_id="t", client_id="c", scopes=["s"], timeout_seconds=5, open_browser=False)

    _login_patching_server(monkeypatch, {"state": "__expected__"})
    with pytest.raises(ProviderAuthError, match="did not include a code"):
        login_with_pkce(tenant_id="t", client_id="c", scopes=["s"], timeout_seconds=5, open_browser=False)


def test_keyring_fallback_failure_and_malformed_values(monkeypatch) -> None:
    monkeypatch.setitem(sys.modules, "keyring", None)
    with pytest.raises(ConfigError, match="requires the optional keyring"):
        save_tokens_to_keyring("graph", {"access_token": "not-logged"})
    assert load_tokens_from_keyring("graph") is None

    state: dict[str, Any] = {}

    class Keyring(types.ModuleType):
        def set_password(self, service: str, provider: str, value: str) -> None:
            state.update(service=service, provider=provider, value=value)

        def get_password(self, service: str, provider: str) -> str:
            return state.get("value", "")

    monkeypatch.setitem(sys.modules, "keyring", Keyring("keyring"))
    save_tokens_to_keyring("graph", {"access_token": "synthetic"})
    assert state["provider"] == "graph" and json.loads(state["value"]) == {"access_token": "synthetic"}
    assert load_tokens_from_keyring("graph") == {"access_token": "synthetic"}
    state["value"] = "not-json"
    assert load_tokens_from_keyring("graph") is None
    state["value"] = "[]"
    assert load_tokens_from_keyring("graph") is None

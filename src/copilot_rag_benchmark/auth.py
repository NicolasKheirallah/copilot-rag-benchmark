"""OAuth 2.0 authorization-code + PKCE helpers for delegated Microsoft tokens.

Tokens are never printed. Optional storage uses the OS keychain via `keyring`;
there is no plaintext token cache. Providers only read credentials at request
time, never from a saved benchmark manifest.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse

from .errors import ConfigError, ProviderAuthError, ProviderError
from .providers.http import HttpTransport, UrllibTransport

GRAPH_SCOPES = {
    "sharepoint": ["Files.Read.All", "Sites.Read.All", "offline_access"],
    "onedrive": ["Files.Read.All", "Sites.Read.All", "offline_access"],
    "externalitem": ["ExternalItem.Read.All", "offline_access"],
}
WORKIQ_SCOPES = ["api://workiq.svc.cloud.microsoft/WorkIQAgent.Ask", "offline_access"]
KEYRING_SERVICE = "copilot-rag-benchmark"


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def create_pkce_pair() -> dict[str, str]:
    verifier = _b64url(secrets.token_bytes(64))
    challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
    return {
        "code_verifier": verifier,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "state": _b64url(secrets.token_bytes(32)),
    }


def pkce_challenge(verifier: str) -> str:
    return _b64url(hashlib.sha256(verifier.encode("ascii")).digest())


def scopes_for(provider: str, graph_data_source: str = "sharepoint") -> list[str]:
    if provider == "workiq":
        return list(WORKIQ_SCOPES)
    if provider == "graph":
        key = graph_data_source.lower()
        if key not in GRAPH_SCOPES:
            raise ConfigError(f"Unsupported Graph data source scope: {graph_data_source}")
        return list(GRAPH_SCOPES[key])
    raise ConfigError("provider must be 'graph' or 'workiq'")


def build_authorization_url(
    *,
    tenant_id: str,
    client_id: str,
    redirect_uri: str,
    scopes: list[str],
    state: str,
    code_challenge: str,
) -> str:
    if not tenant_id or not client_id:
        raise ConfigError("tenant_id and client_id are required; never embed a client secret in a public client")
    query = urlencode(
        {
            "client_id": client_id,
            "response_type": "code",
            "redirect_uri": redirect_uri,
            "response_mode": "query",
            "scope": " ".join(scopes),
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
    )
    return f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/authorize?{query}"


def exchange_authorization_code(
    *,
    tenant_id: str,
    client_id: str,
    code: str,
    redirect_uri: str,
    code_verifier: str,
    transport: HttpTransport | None = None,
    timeout_seconds: float = 30.0,
) -> dict[str, Any]:
    """Exchange an authorization code using PKCE (no client secret)."""

    http = transport or UrllibTransport()
    token_endpoint = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
    response = http.request(
        "POST",
        token_endpoint,
        headers={"Accept": "application/json"},
        form_body={
            "client_id": client_id,
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "code_verifier": code_verifier,
        },
        timeout=timeout_seconds,
    )
    if response.status != 200:
        raise ProviderAuthError(
            f"Microsoft identity platform rejected the authorization-code exchange (HTTP {response.status}). "
            "Check redirect URI, client public-client settings, delegated scopes, and admin consent.",
            http_status=response.status,
        )
    try:
        payload = request_json_object(response.body)
    except Exception as exc:
        raise ProviderError("Token endpoint returned an unreadable JSON response.", code="MALFORMED_TOKEN_RESPONSE") from exc
    if "access_token" not in payload:
        raise ProviderAuthError("Token endpoint response did not include an access_token.")
    return payload


def request_json_object(body: bytes) -> dict[str, Any]:
    value = json.loads(body.decode("utf-8"))
    if not isinstance(value, dict):
        raise ValueError("expected a JSON object")
    return value


class _CallbackHandler(BaseHTTPRequestHandler):
    captured: dict[str, str] = {}
    expected_path = "/callback"
    expected_state: str | None = None

    def do_GET(self) -> None:  # noqa: N802 - stdlib interface
        parsed = urlparse(self.path)
        if parsed.path != self.expected_path:
            self.send_response(404)
            self.end_headers()
            return
        query = parse_qs(parsed.query)
        candidate = {key: values[0] for key, values in query.items() if values}
        state_matches = self.expected_state is not None and candidate.get("state") == self.expected_state
        if state_matches:
            # Store on the class: a handler instance is discarded after this
            # request, while the waiting login loop polls the class attribute.
            type(self).captured = candidate
            status = 200 if "code" in candidate or "error" in candidate else 400
            detail = (
                "The authorization response was received. You can close this window and return to the terminal."
                if status == 200
                else "This callback did not contain an authorization response."
            )
        else:
            # Do not capture or consume the pending sign-in on a stray or
            # wrong-state callback. The login loop keeps waiting for the
            # callback that matches the state generated for this flow.
            status = 400
            detail = "This callback does not match the current sign-in request and was ignored."
        body = (
            "<!doctype html><html lang='en'><head><meta charset='utf-8'><title>Sign-in callback</title></head>"
            "<body><main><h1>Copilot RAG Benchmark sign-in</h1><p>"
            + detail
            + "</p></main></body></html>"
        ).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return  # never log query strings or authorization codes


def login_with_pkce(
    *,
    tenant_id: str,
    client_id: str,
    scopes: list[str],
    open_browser: bool = True,
    timeout_seconds: int = 180,
    redirect_port: int = 0,
    transport: HttpTransport | None = None,
) -> dict[str, Any]:
    """Run a loopback authorization-code + PKCE flow.

    Returns the token response to the caller. Use `save_tokens_to_keyring`
    explicitly for OS-keychain persistence; nothing is written to disk here.
    """

    if not 0 <= redirect_port <= 65535:
        raise ConfigError("redirect_port must be 0 (ephemeral) or a TCP port from 1 to 65535.")
    pkce = create_pkce_pair()
    try:
        server = HTTPServer(("127.0.0.1", redirect_port), _CallbackHandler)
    except OSError as exc:
        raise ConfigError(
            f"Could not bind the loopback sign-in callback port {redirect_port}: {exc}. "
            "Use a different --redirect-port that matches the app registration redirect URI."
        ) from exc
    server.timeout = 1.0
    port = server.server_address[1]
    redirect_uri = f"http://127.0.0.1:{port}/callback"
    _CallbackHandler.captured = {}
    _CallbackHandler.expected_path = "/callback"
    _CallbackHandler.expected_state = pkce["state"]
    url = build_authorization_url(
        tenant_id=tenant_id,
        client_id=client_id,
        redirect_uri=redirect_uri,
        scopes=scopes,
        state=pkce["state"],
        code_challenge=pkce["code_challenge"],
    )
    if open_browser:
        opened = webbrowser.open(url, new=1, autoraise=True)
        if not opened:
            print("Open this URL in a browser to continue delegated sign-in:")
            print(url)
    else:
        print(url)
    deadline = time.monotonic() + timeout_seconds
    try:
        while not _CallbackHandler.captured and time.monotonic() < deadline:
            server.handle_request()
    finally:
        server.server_close()
    captured = _CallbackHandler.captured
    if not captured:
        raise ProviderAuthError("Delegated sign-in timed out before the loopback callback was received.")
    if captured.get("state") != pkce["state"]:
        raise ProviderAuthError("OAuth state mismatch; the callback was rejected.")
    if "error" in captured:
        raise ProviderAuthError(
            "Authorization endpoint returned an error: "
            + str(captured.get("error"))[:120]
            + " — check admin consent and requested delegated scopes."
        )
    if "code" not in captured:
        raise ProviderAuthError("Authorization callback did not include a code.")
    return exchange_authorization_code(
        tenant_id=tenant_id,
        client_id=client_id,
        code=captured["code"],
        redirect_uri=redirect_uri,
        code_verifier=pkce["code_verifier"],
        transport=transport,
    )


def save_tokens_to_keyring(provider: str, tokens: dict[str, Any]) -> None:
    try:
        import keyring  # type: ignore[import-not-found]
    except ImportError as exc:
        raise ConfigError(
            "Secure token storage requires the optional keyring extra: install 'copilot-rag-benchmark[keyring]'. "
            "No plaintext token fallback is provided."
        ) from exc
    keyring.set_password(KEYRING_SERVICE, provider, json.dumps(tokens))


def load_tokens_from_keyring(provider: str) -> dict[str, Any] | None:
    try:
        import keyring  # type: ignore[import-not-found]
    except ImportError:
        return None
    raw = keyring.get_password(KEYRING_SERVICE, provider)
    if not raw:
        return None
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None

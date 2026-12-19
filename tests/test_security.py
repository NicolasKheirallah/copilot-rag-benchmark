"""Security-focused checks: PKCE, credential non-disclosure, and error hygiene."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from typer.testing import CliRunner

from copilot_rag_benchmark.auth import (
    build_authorization_url,
    create_pkce_pair,
    exchange_authorization_code,
    pkce_challenge,
    scopes_for,
)
from copilot_rag_benchmark.cli import app
from copilot_rag_benchmark.errors import ConfigError, ProviderAuthError
from copilot_rag_benchmark.providers.http import HttpResponse
from copilot_rag_benchmark.providers.microsoft_common import map_http_error
from copilot_rag_benchmark.reporting import _markdown_text


class TokenTransport:
    def __init__(self, response: HttpResponse) -> None:
        self.response = response
        self.calls: list[dict[str, Any]] = []

    def request(self, method: str, url: str, **kwargs: Any) -> HttpResponse:
        self.calls.append({"method": method, "url": url, **kwargs})
        return self.response


def test_pkce_is_public_client_s256_and_has_no_client_secret() -> None:
    first = create_pkce_pair()
    second = create_pkce_pair()
    assert first["code_challenge_method"] == "S256"
    assert pkce_challenge(first["code_verifier"]) == first["code_challenge"]
    assert len(first["code_verifier"]) >= 43  # RFC 7636 verifier entropy
    assert first["code_verifier"] != second["code_verifier"]
    assert first["state"] != second["state"]
    url = build_authorization_url(
        tenant_id="11111111-2222-3333-4444-555555555555",
        client_id="public-client-id",
        redirect_uri="http://127.0.0.1:8123/callback",
        scopes=scopes_for("graph", "sharepoint"),
        state=first["state"],
        code_challenge=first["code_challenge"],
    )
    parts = urlsplit(url)
    query = parse_qs(parts.query)
    assert parts.netloc == "login.microsoftonline.com"
    assert query["response_type"] == ["code"]
    assert query["code_challenge_method"] == ["S256"]
    assert query["code_challenge"] == [first["code_challenge"]]
    assert query["state"] == [first["state"]]
    assert query["redirect_uri"] == ["http://127.0.0.1:8123/callback"]
    assert "client_secret" not in query and "client-secret" not in url
    assert set(query["scope"][0].split()) == {"Files.Read.All", "Sites.Read.All", "offline_access"}
    assert "ExternalItem.Read.All" in scopes_for("graph", "externalitem")
    assert "api://workiq.svc.cloud.microsoft/WorkIQAgent.Ask" in scopes_for("workiq")
    with pytest.raises(ConfigError):
        scopes_for("graph", "not-a-source")
    with pytest.raises(ConfigError):
        build_authorization_url(
            tenant_id="",
            client_id="",
            redirect_uri="http://127.0.0.1:8123/callback",
            scopes=[],
            state="s",
            code_challenge="c",
        )


def test_authorization_code_exchange_uses_pkce_and_never_a_client_secret() -> None:
    pair = create_pkce_pair()
    transport = TokenTransport(
        HttpResponse(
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
    )
    tokens = exchange_authorization_code(
        tenant_id="tenant-id",
        client_id="public-client",
        code="authorization-code",
        redirect_uri="http://127.0.0.1:8123/callback",
        code_verifier=pair["code_verifier"],
        transport=transport,
        timeout_seconds=5.0,
    )
    assert tokens["access_token"] == "synthetic-access-token"
    call = transport.calls[0]
    assert call["method"] == "POST"
    assert call["url"] == "https://login.microsoftonline.com/tenant-id/oauth2/v2.0/token"
    form = call["form_body"]
    assert form["grant_type"] == "authorization_code"
    assert form["code"] == "authorization-code"
    assert form["code_verifier"] == pair["code_verifier"]
    assert form["client_id"] == "public-client"
    assert "client_secret" not in form
    # No token-bearing values are placed in headers.
    assert "synthetic-access-token" not in json.dumps(call.get("headers") or {})


def test_token_exchange_failure_does_not_echo_response_body_or_token() -> None:
    transport = TokenTransport(
        HttpResponse(
            status=401,
            body=b'{"error":"invalid_client","secret_detail":"echoed-secret-should-not-appear"}',
        )
    )
    with pytest.raises(ProviderAuthError) as exc:
        exchange_authorization_code(
            tenant_id="tenant",
            client_id="public-client",
            code="code",
            redirect_uri="http://127.0.0.1:8123/callback",
            code_verifier="verifier",
            transport=transport,
        )
    assert "echoed-secret-should-not-appear" not in str(exc.value)
    assert "echoed-secret-should-not-appear" not in exc.value.message
    transport = TokenTransport(HttpResponse(status=200, body=b'["not-an-object"]'))
    with pytest.raises(Exception) as exc2:
        exchange_authorization_code(
            tenant_id="tenant",
            client_id="public-client",
            code="code",
            redirect_uri="http://127.0.0.1:8123/callback",
            code_verifier="verifier",
            transport=transport,
        )
    assert "not-an-object" not in str(exc2.value)


def test_http_error_mapping_does_not_echo_provider_secret_in_body() -> None:
    secret_marker = "secret-bearer-token-do-not-echo"
    response = HttpResponse(
        status=401,
        headers={"www-authenticate": f'Bearer error="invalid_token", error_description="{secret_marker}"'},
        body=json.dumps({"error": {"message": f"invalid token: Bearer {secret_marker} rejected"}}).encode(),
    )
    error = map_http_error(response, provider="Test API")
    assert isinstance(error, ProviderAuthError)
    assert secret_marker not in str(error)
    assert secret_marker not in error.message
    assert "Policy denials are not retried" in error.message


def test_markdown_safety_helper_neutralises_html_tables_and_line_injection() -> None:
    hostile = '<script>alert("x")</script>\n```\n| injected | & "quote"'
    escaped = _markdown_text(hostile)
    assert "<" not in escaped and ">" not in escaped
    assert "\n" not in escaped and "\r" not in escaped
    assert "\\|" in escaped
    assert escaped.count("|") == escaped.count("\\|")
    assert "&lt;script&gt;" in escaped
    assert "&amp;" in escaped
    assert "&quot;" not in escaped  # quotes are safe inside Markdown table prose
    # Backslashes/backticks do not re-open raw HTML; the helper is defense in
    # depth, while HTML/JSON/CSV exporters use their native escaping.
    second = _markdown_text("```` <img src=x onerror=alert(1)>")
    assert "<img" not in second


def test_doctor_json_never_prints_credential_values(tmp_path: Path) -> None:
    runner = CliRunner()
    workspace = tmp_path / "doctor-workspace"
    initial = runner.invoke(app, ["-w", str(workspace), "init", "--json"])
    assert initial.exit_code == 0
    secret = "super-secret-bearer-token-value-123"
    result = runner.invoke(
        app,
        ["-w", str(workspace), "doctor", "--json"],
        env={"COPILOT_RAG_GRAPH_TOKEN": secret, "COPILOT_RAG_WORKIQ_TOKEN": secret + "-workiq"},
    )
    output = (result.stdout or "") + (getattr(result, "stderr", "") or "")
    assert secret not in output
    assert secret + "-workiq" not in output
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError:
        pytest.fail(f"doctor --json did not emit JSON: {output[:1000]}")
    assert payload["version"]
    # Credential *presence* may be reported, never the credential value.
    serialized = json.dumps(payload)
    assert "super-secret" not in serialized

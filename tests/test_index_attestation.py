"""Optional shared-key HMAC for declared index snapshot metadata."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError
from typer.testing import CliRunner

from copilot_rag_benchmark.cli import app
from copilot_rag_benchmark.errors import ConfigError
from copilot_rag_benchmark.index_attestation import (
    MIN_SNAPSHOT_KEY_BYTES,
    sign_index_snapshot,
    snapshot_attestation_payload,
    snapshot_attestation_summary,
    verify_index_snapshot_signature,
)
from copilot_rag_benchmark.models import ProviderConfig

runner = CliRunner()
SHA = "a" * 64
KEY = "k" * MIN_SNAPSHOT_KEY_BYTES


def test_hmac_snapshot_sign_verify_binds_provider_id_id_and_digest() -> None:
    signature = sign_index_snapshot("provider-a", "snap-1", SHA, KEY)
    assert signature.startswith("hmac-sha256:") and len(signature) == len("hmac-sha256:") + 64
    assert signature == sign_index_snapshot("provider-a", "snap-1", SHA, KEY)
    assert verify_index_snapshot_signature("provider-a", "snap-1", SHA, signature, KEY) is True
    for args in (
        ("provider-b", "snap-1", SHA, signature, KEY),
        ("provider-a", "snap-2", SHA, signature, KEY),
        ("provider-a", "snap-1", "b" * 64, signature, KEY),
        ("provider-a", "snap-1", SHA, signature, "z" * 32),
        ("provider-a", "snap-1", SHA, "bad-signature", KEY),
        ("provider-a", "snap-1", SHA, signature.upper(), KEY),
    ):
        assert verify_index_snapshot_signature(*args) is False
    with pytest.raises(ConfigError, match="at least 32"):
        sign_index_snapshot("p", "s", SHA, "short")
    with pytest.raises(ConfigError, match="64 lowercase"):
        snapshot_attestation_payload("p", "s", "A" * 64)
    with pytest.raises(ConfigError, match="non-empty"):
        snapshot_attestation_payload(" ", "s", SHA)


def test_provider_config_accepts_optional_signature_and_summary_discloses_limit() -> None:
    signature = sign_index_snapshot("p1", "snap", SHA, KEY)
    provider = ProviderConfig(
        id="p1", provider="copilot-retrieval", name="P1", execution_mode="live",
        index_snapshot_id="snap", index_snapshot_sha256=SHA, index_snapshot_signature=signature,
    )
    summary = snapshot_attestation_summary(provider)
    assert summary["signature_supplied"] is True
    assert summary["identity_or_public_attestation"] is False
    assert summary["attestation_kind"] == "shared-key-hmac-sha256"
    assert any("not public-key" in item for item in summary["limitations"])
    unsigned = ProviderConfig(
        id="p1", provider="copilot-retrieval", name="P1", execution_mode="live",
        index_snapshot_id="snap", index_snapshot_sha256=SHA,
    )
    assert snapshot_attestation_summary(unsigned)["attestation_kind"] == "declared-only"
    for changes in (
        {"index_snapshot_signature": signature},
        {"index_snapshot_id": "snap", "index_snapshot_sha256": SHA, "index_snapshot_signature": "bad"},
    ):
        with pytest.raises(ValidationError, match="index_snapshot"):
            ProviderConfig(id="p1", provider="x", name="P1", **changes)


def test_snapshot_sign_and_verify_cli_never_prints_key() -> None:
    signed = runner.invoke(
        app, ["snapshot-sign", "--provider-id", "p1", "--snapshot-id", "snap", "--sha256", SHA, "--json"],
        env={"COPILOT_RAG_INDEX_SNAPSHOT_KEY": KEY},
    )
    assert signed.exit_code == 0, signed.output
    payload = json.loads(signed.output)
    signature = payload["index_snapshot_signature"]
    assert signature.startswith("hmac-sha256:") and KEY not in signed.output
    verified = runner.invoke(
        app, [
            "snapshot-verify", "--provider-id", "p1", "--snapshot-id", "snap",
            "--sha256", SHA, "--signature", signature, "--json",
        ],
        env={"COPILOT_RAG_INDEX_SNAPSHOT_KEY": KEY},
    )
    assert verified.exit_code == 0, verified.output
    assert json.loads(verified.output)["verified"] is True
    rejected = runner.invoke(
        app, [
            "snapshot-verify", "--provider-id", "p2", "--snapshot-id", "snap",
            "--sha256", SHA, "--signature", signature,
        ],
        env={"COPILOT_RAG_INDEX_SNAPSHOT_KEY": KEY},
    )
    assert rejected.exit_code != 0 and "mismatch" in rejected.output
    missing = runner.invoke(
        app, ["snapshot-sign", "--provider-id", "p1", "--snapshot-id", "snap", "--sha256", SHA],
        env={"COPILOT_RAG_INDEX_SNAPSHOT_KEY": ""},
    )
    assert missing.exit_code != 0 and "not set" in missing.output

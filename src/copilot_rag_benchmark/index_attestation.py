"""Optional shared-key HMAC attestation for declared provider index snapshot metadata."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from typing import Any

from .errors import ConfigError

SNAPSHOT_SIGNATURE_PREFIX = "hmac-sha256:"
MIN_SNAPSHOT_KEY_BYTES = 32
_SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def snapshot_attestation_payload(provider_id: str, snapshot_id: str, snapshot_sha256: str) -> bytes:
    if not provider_id.strip() or not snapshot_id.strip():
        raise ConfigError("provider_id and snapshot_id must be non-empty.")
    if not _SHA_RE.fullmatch(snapshot_sha256):
        raise ConfigError("snapshot_sha256 must be 64 lowercase hexadecimal characters.")
    return json.dumps(
        {
            "purpose": "copilot-rag-index-snapshot-v1",
            "provider_id": provider_id,
            "snapshot_id": snapshot_id,
            "snapshot_sha256": snapshot_sha256,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def _validate_key(key: str) -> bytes:
    if not isinstance(key, str) or len(key.encode("utf-8")) < MIN_SNAPSHOT_KEY_BYTES:
        raise ConfigError(f"Snapshot signing key must contain at least {MIN_SNAPSHOT_KEY_BYTES} UTF-8 bytes.")
    return key.encode("utf-8")


def sign_index_snapshot(provider_id: str, snapshot_id: str, snapshot_sha256: str, key: str) -> str:
    key_bytes = _validate_key(key)
    digest = hmac.new(
        key_bytes, snapshot_attestation_payload(provider_id, snapshot_id, snapshot_sha256), hashlib.sha256
    ).hexdigest()
    return f"{SNAPSHOT_SIGNATURE_PREFIX}{digest}"


def verify_index_snapshot_signature(
    provider_id: str, snapshot_id: str, snapshot_sha256: str, signature: str, key: str
) -> bool:
    key_bytes = _validate_key(key)
    if not isinstance(signature, str) or not signature.startswith(SNAPSHOT_SIGNATURE_PREFIX):
        return False
    supplied = signature[len(SNAPSHOT_SIGNATURE_PREFIX):]
    if not re.fullmatch(r"[0-9a-f]{64}", supplied):
        return False
    expected = hmac.new(
        key_bytes, snapshot_attestation_payload(provider_id, snapshot_id, snapshot_sha256), hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, supplied)


def snapshot_attestation_summary(provider: Any) -> dict[str, Any]:
    signature = getattr(provider, "index_snapshot_signature", None)
    return {
        "index_snapshot_id": getattr(provider, "index_snapshot_id", None),
        "index_snapshot_sha256": getattr(provider, "index_snapshot_sha256", None),
        "signature_supplied": bool(signature),
        "attestation_kind": "shared-key-hmac-sha256" if signature else "declared-only",
        "identity_or_public_attestation": False,
        "limitations": [
            "Metadata and optional HMAC are supplied locally, not fetched from or attested by the provider.",
            "Symmetric HMAC proves possession of a shared key to verifiers holding that key; it is not public-key or independent identity attestation.",
        ],
    }

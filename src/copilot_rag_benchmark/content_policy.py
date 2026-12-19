"""Fail-closed content-protection checks for enterprise retrieval content."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from .errors import ConfigError
from .models import RetrievedHit


def content_protection_allowed(value: Any) -> bool:
    """Return True only for a recognized explicit allow outcome.

    Microsoft's Work IQ documentation warns that missing, failed, blocked, or
    unrecognized ``contentProtection`` values are not allow decisions. The
    adapter therefore accepts only an explicit ``allowed`` status.
    """

    if isinstance(value, str):
        return value.strip().casefold() == "allowed"
    if isinstance(value, dict):
        status = value.get("status")
        if not isinstance(status, str) or status.strip().casefold() != "allowed":
            return False
        return not (value.get("blocked") is True or value.get("allowed") is False)
    return False


def hit_disclosure_status(hit: RetrievedHit) -> str:
    """Classify whether a hit may leave the workspace for an external model."""

    if "content_protection" not in hit.metadata:
        return "not-applicable"
    return "allowed" if content_protection_allowed(hit.metadata.get("content_protection")) else "withheld"


def ensure_outbound_evidence_allowed(hits: Sequence[RetrievedHit]) -> None:
    """Refuse external-model calls when any recorded hit lacks an allow outcome.

    This is defense in depth for runs recorded before the Work IQ normalization
    fix. Callers must not silently filter and re-index evidence because citation
    ranks refer to the original recorded positions.
    """

    withheld_positions = [
        str(index) for index, hit in enumerate(hits, start=1) if hit_disclosure_status(hit) == "withheld"
    ]
    if withheld_positions:
        raise ConfigError(
            "Refusing to send recorded evidence to an external model: one or more hits have missing, "
            "blocked, failed, or unrecognized contentProtection (1-based recorded positions: "
            + ", ".join(withheld_positions[:10])
            + "). Re-run retrieval with an allowed outcome or remove the content from this run."
        )

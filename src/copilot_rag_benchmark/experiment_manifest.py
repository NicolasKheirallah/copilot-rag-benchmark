"""Portable, unsigned experiment lineage manifests linking run provenance and evaluators."""

from __future__ import annotations

import copy
import hashlib
import hmac
from collections.abc import Sequence
from typing import Any

from . import __version__
from .analysis import build_run_detail, get_run_context, public_provider_config
from .datasets import dataset_manifest_sha256
from .errors import ConfigError
from .store import RunStore
from .util import canonical_json, redact_mapping, sha256_text, utc_now_iso
from .workspace import Workspace

EXPERIMENT_MANIFEST_SCHEMA = "copilot-rag-benchmark-experiment-manifest-v1"
TERMINAL_RUN_STATUSES = {"completed", "completed_with_errors", "failed", "cancelled"}
MIN_SIGNING_KEY_BYTES = 32


def _manifest_digest_input(manifest: dict[str, Any]) -> dict[str, Any]:
    """Content covered by manifest_sha256; signature metadata is excluded."""

    return {
        key: value
        for key, value in manifest.items()
        if key not in {"generated_at_utc", "manifest_sha256", "signature"}
    }


def _signature_message(manifest: dict[str, Any]) -> str:
    payload = {key: value for key, value in manifest.items() if key != "signature"}
    return canonical_json(payload)


def sign_experiment_manifest(
    manifest: dict[str, Any],
    signing_key: str,
    *,
    signing_key_source: str = "caller-supplied",
) -> dict[str, Any]:
    """Attach a symmetric HMAC-SHA256 signature; never serializes the key.

    HMAC proves knowledge of the shared key to a verifier that already holds
    that key. It is not a public-key identity, trusted timestamp or independent
    organizational attestation; key distribution remains the caller's duty.
    """

    if not isinstance(signing_key, str) or len(signing_key.encode("utf-8")) < MIN_SIGNING_KEY_BYTES:
        raise ConfigError(f"Signing key must contain at least {MIN_SIGNING_KEY_BYTES} UTF-8 bytes.")
    signed = copy.deepcopy(manifest)
    digest = hmac.new(
        signing_key.encode("utf-8"), _signature_message(signed).encode("utf-8"), hashlib.sha256
    ).hexdigest()
    signed["signature"] = {
        "signed": True,
        "kind": "hmac-sha256",
        "algorithm": "HMAC-SHA256",
        "value": digest,
        "key_source": signing_key_source,
        "authenticated_scope": "canonical manifest content excluding signature",
        "notice": (
            "Symmetric HMAC proves possession of a shared key to verifiers holding that key. "
            "It is not public-key identity, a trusted timestamp, or independent organizational attestation."
        ),
    }
    return signed


def verify_experiment_manifest(
    manifest: dict[str, Any],
    *,
    signing_key: str | None = None,
    require_signed: bool = False,
) -> dict[str, Any]:
    """Verify manifest digest and optional HMAC signature without mutating input."""

    if not isinstance(manifest, dict):
        return {"ok": False, "digest_valid": False, "signature_status": "invalid", "reason": "Manifest is not a JSON object."}
    if manifest.get("schema") != EXPERIMENT_MANIFEST_SCHEMA:
        return {"ok": False, "digest_valid": False, "signature_status": "invalid", "reason": "Unsupported experiment manifest schema."}
    expected_digest = sha256_text(canonical_json(_manifest_digest_input(manifest)))
    digest_valid = hmac.compare_digest(str(manifest.get("manifest_sha256") or ""), expected_digest)
    signature = manifest.get("signature") if isinstance(manifest.get("signature"), dict) else {}
    signed = signature.get("signed") is True
    base = {
        "manifest_sha256": manifest.get("manifest_sha256"),
        "recomputed_manifest_sha256": expected_digest,
        "digest_valid": digest_valid,
    }
    if not digest_valid:
        return {**base, "ok": False, "signature_status": "invalid", "reason": "Manifest digest mismatch (content modified or digest invalid)."}
    if not signed:
        if require_signed:
            return {**base, "ok": False, "signature_status": "unsigned", "reason": "A signed manifest is required."}
        return {**base, "ok": True, "signature_status": "unsigned", "reason": "Digest valid; manifest is unsigned and provides no signer authenticity."}
    if signature.get("kind") != "hmac-sha256" or signature.get("algorithm") != "HMAC-SHA256":
        return {**base, "ok": False, "signature_status": "invalid", "reason": "Unsupported signature kind/algorithm."}
    if signing_key is None:
        return {**base, "ok": False, "signature_status": "key_required", "reason": "Manifest is signed; a signing key is required for verification."}
    if not isinstance(signing_key, str) or len(signing_key.encode("utf-8")) < MIN_SIGNING_KEY_BYTES:
        return {**base, "ok": False, "signature_status": "invalid", "reason": "Signing key is too short or invalid."}
    expected_signature = hmac.new(
        signing_key.encode("utf-8"), _signature_message(manifest).encode("utf-8"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(str(signature.get("value") or ""), expected_signature):
        return {**base, "ok": False, "signature_status": "invalid", "reason": "HMAC signature mismatch."}
    return {
        **base,
        "ok": True,
        "signature_status": "verified",
        "authenticated_scope": "canonical manifest content excluding signature",
        "notice": "Verified HMAC with the supplied shared key; not independent identity or timestamp attestation.",
    }


def _evaluation_lineage(items: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    lineage: list[dict[str, Any]] = []
    for item in items:
        evaluator = item.get("evaluator") or {}
        lineage.append(
            {
                "evaluation_id": item.get("evaluation_id") or item.get("id"),
                "provider_id": item.get("provider_id"),
                "evaluated_at": item.get("evaluated_at") or item.get("created_at"),
                "evaluator": {
                    key: evaluator.get(key)
                    for key in ("id", "name", "version", "kind", "prompt_version")
                    if evaluator.get(key) is not None
                },
                "answers_sha256": item.get("answers_sha256"),
                "summary": item.get("summary"),
            }
        )
    return lineage


def build_experiment_manifest(
    store: RunStore,
    workspace: Workspace,
    run_ids: Sequence[str],
    *,
    generated_at_utc: str | None = None,
    signing_key: str | None = None,
    signing_key_source: str = "caller-supplied",
) -> dict[str, Any]:
    """Build a portable lineage manifest for one or more runs.

    Contains settings/provenance and evaluation references, not raw answers,
    raw provider responses or provider credentials. It is unsigned: the digest
    detects accidental edits only and is not an authenticated attestation.
    """
    ordered_ids = list(dict.fromkeys(run_ids))
    if not ordered_ids:
        raise ValueError("At least one run id is required for an experiment manifest.")
    runs: list[dict[str, Any]] = []
    group_runs: dict[tuple[str, str, str], list[str]] = {}
    for run_id in ordered_ids:
        record, bundle = get_run_context(store, workspace, run_id)
        detail = build_run_detail(
            store,
            workspace,
            run_id,
            include_queries=False,
            include_query_hits=False,
            include_raw=False,
            include_threshold_sensitivity=False,
        )
        if record.status not in TERMINAL_RUN_STATUSES:
            raise ConfigError(
                f"Experiment manifest export requires a terminal run; {run_id} is {record.status}. "
                "Wait for completion, failure or cancellation so digests are stable."
            )
        config = redact_mapping(record.config.model_dump(mode="json"))
        config.pop("notes", None)
        config["providers"] = [
            {key: value for key, value in public_provider_config(provider).items() if key != "notes"}
            for provider in record.config.providers
        ]
        environment = record.environment.model_dump(mode="json")
        environment.pop("machine", None)
        environment.pop("timezone", None)
        comparability = detail["comparability"]
        group_key = (
            bundle.manifest.id,
            bundle.manifest.version,
            bundle.manifest.content_sha256,
        )
        group_runs.setdefault(group_key, []).append(run_id)
        runs.append(
            {
                "run_id": run_id,
                "name": record.config.name,
                "status": record.status,
                "created_at": record.created_at.isoformat(),
                "finished_at": record.finished_at.isoformat() if record.finished_at else None,
                "environment": environment,
                "config": config,
                "dataset": {
                    "id": bundle.manifest.id,
                    "version": bundle.manifest.version,
                    "content_sha256": bundle.manifest.content_sha256,
                    "manifest_sha256": dataset_manifest_sha256(bundle),
                    "synthetic": bundle.manifest.synthetic,
                    "source": bundle.manifest.source,
                    "license": bundle.manifest.license,
                },
                "comparability": {
                    "status": comparability.get("status"),
                    "rankings_allowed": comparability.get("rankings_allowed"),
                    "summary": comparability.get("summary"),
                },
                "totals": detail["totals"],
                "report_snapshot_sha256": sha256_text(canonical_json(detail)),
                "report_digest_scope": (
                    "SHA-256 of canonical reduced run-detail (queries omitted); recomputable locally, not a "
                    "signature and not necessarily identical to a separately downloaded full report."
                ),
                "answer_evaluations": _evaluation_lineage(store.list_answer_evaluations(run_id)),
                "judge_evaluations": _evaluation_lineage(store.list_judge_evaluations(run_id)),
            }
        )
    manifest: dict[str, Any] = {
        "schema": EXPERIMENT_MANIFEST_SCHEMA,
        "generated_at_utc": generated_at_utc or utc_now_iso(),
        "application": {"name": "copilot-rag-benchmark", "version": __version__},
        "signature": {
            "signed": False,
            "kind": "none",
            "notice": "Unsigned local lineage manifest; its digest detects accidental edits but is not an attested signature.",
        },
        "dataset_groups": [
            {
                "dataset_id": key[0],
                "dataset_version": key[1],
                "content_sha256": key[2],
                "run_ids": sorted(ids),
            }
            for key, ids in sorted(group_runs.items())
        ],
        "runs": runs,
        "excluded": [
            "raw_provider_responses", "raw_answers", "provider_secrets", "run_notes", "provider_notes",
            "environment_machine_architecture", "timezone",
        ],
        "limitations": [
            "Hash linkage is not a signature, trusted timestamp or authenticated build attestation.",
            "Deterministic report-snapshot digests cover the reduced run detail, not external provider state.",
            "Evaluator lineage is metadata only; uncalibrated judge estimates remain estimates.",
        ],
    }
    # Signature metadata is never part of the content digest, so unsigned and
    # signed forms bind the same content and signing cannot create a cycle.
    manifest["manifest_sha256"] = sha256_text(canonical_json(_manifest_digest_input(manifest)))
    if signing_key is not None:
        manifest = sign_experiment_manifest(
            manifest, signing_key, signing_key_source=signing_key_source
        )
    return manifest

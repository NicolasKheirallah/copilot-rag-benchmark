"""Portable, unsigned experiment lineage manifests linking run provenance and evaluators."""

from __future__ import annotations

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
    digest_input = {key: value for key, value in manifest.items() if key not in {"generated_at_utc", "manifest_sha256"}}
    manifest["manifest_sha256"] = sha256_text(canonical_json(digest_input))
    return manifest

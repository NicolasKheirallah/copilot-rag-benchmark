"""Portable unsigned experiment-lineage manifest contracts."""

from __future__ import annotations

import json

import pytest

from copilot_rag_benchmark.errors import ConfigError
from copilot_rag_benchmark.experiment_manifest import (
    EXPERIMENT_MANIFEST_SCHEMA,
    build_experiment_manifest,
)
from copilot_rag_benchmark.providers import default_provider_config
from copilot_rag_benchmark.runner import environment_snapshot
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.util import canonical_json, sha256_text


def _all_keys(value):
    if isinstance(value, dict):
        return set(value) | {key for child in value.values() for key in _all_keys(child)}
    if isinstance(value, list):
        return {key for child in value for key in _all_keys(child)}
    return set()


def test_experiment_manifest_links_two_runs_with_stable_digest_and_no_raw_payloads(
    workspace, run_local
) -> None:
    provider_with_note = default_provider_config("local-bm25").model_copy(
        update={"notes": "host-local provider note that must not travel"}
    )
    first = run_local(name="lineage first", bootstrap_samples=5, providers=[provider_with_note])["run_id"]
    second = run_local(name="lineage second", bootstrap_samples=5)["run_id"]
    with RunStore(workspace) as store:
        generated_at = "2026-12-19T00:00:00+00:00"
        manifest = build_experiment_manifest(
            store, workspace, [first, second, first], generated_at_utc=generated_at
        )
        repeated = build_experiment_manifest(
            store, workspace, [first, second], generated_at_utc=generated_at
        )
    assert manifest["schema"] == EXPERIMENT_MANIFEST_SCHEMA
    assert manifest["generated_at_utc"] == generated_at
    assert manifest["signature"]["signed"] is False and manifest["signature"]["kind"] == "none"
    assert [run["run_id"] for run in manifest["runs"]] == [first, second]
    assert manifest["manifest_sha256"] == repeated["manifest_sha256"]
    digest_input = {key: value for key, value in manifest.items() if key not in {"generated_at_utc", "manifest_sha256"}}
    assert manifest["manifest_sha256"] == sha256_text(canonical_json(digest_input))
    assert len(manifest["dataset_groups"]) == 1
    group = manifest["dataset_groups"][0]
    assert group["run_ids"] == sorted([first, second])
    assert group["content_sha256"] == manifest["runs"][0]["dataset"]["content_sha256"]
    for run in manifest["runs"]:
        assert "notes" not in run["config"]
        assert all("notes" not in provider for provider in run["config"]["providers"])
        assert "machine" not in run["environment"] and "timezone" not in run["environment"]
        assert "query_results" not in run and "queries" not in run
        assert len(run["report_snapshot_sha256"]) == 64
        assert run["report_digest_scope"].startswith("SHA-256 of canonical reduced run-detail")
        keys = _all_keys(run)
        assert "raw_response" not in keys and "raw_content" not in keys
        assert isinstance(run["answer_evaluations"], list)
        assert isinstance(run["judge_evaluations"], list)
        assert group["content_sha256"] == run["dataset"]["content_sha256"]
    serialized = json.dumps(manifest)
    assert "host-local provider note" not in serialized
    assert "environment_machine_architecture" in manifest["excluded"] and "provider_notes" in manifest["excluded"]


def test_experiment_manifest_rejects_nonterminal_runs_for_stable_digest(workspace, config_factory) -> None:
    with RunStore(workspace) as store:
        store.create_run(
            "run_active_manifest", config_factory(), environment_snapshot(1), pairs=[], initial_status="running"
        )
        with pytest.raises(ConfigError, match="requires a terminal run"):
            build_experiment_manifest(store, workspace, ["run_active_manifest"])

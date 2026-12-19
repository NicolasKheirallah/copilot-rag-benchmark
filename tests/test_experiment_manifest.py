"""Portable unsigned experiment-lineage manifest contracts."""

from __future__ import annotations

import json

import pytest
from typer.testing import CliRunner

from copilot_rag_benchmark.cli import app
from copilot_rag_benchmark.errors import ConfigError
from copilot_rag_benchmark.experiment_manifest import (
    EXPERIMENT_MANIFEST_SCHEMA,
    build_experiment_manifest,
    sign_experiment_manifest,
    verify_experiment_manifest,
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
    digest_input = {
        key: value for key, value in manifest.items()
        if key not in {"generated_at_utc", "manifest_sha256", "signature"}
    }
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


def test_experiment_manifest_hmac_signing_and_verification_are_fail_closed(workspace, run_local) -> None:
    run_id = run_local(name="signed lineage", bootstrap_samples=5)["run_id"]
    key = "k" * 32
    with RunStore(workspace) as store:
        unsigned = build_experiment_manifest(store, workspace, [run_id])
        signed = build_experiment_manifest(
            store, workspace, [run_id], signing_key=key, signing_key_source="environment:TEST_MANIFEST_KEY"
        )
    unsigned_report = verify_experiment_manifest(unsigned)
    assert unsigned_report["ok"] is True and unsigned_report["signature_status"] == "unsigned"
    assert verify_experiment_manifest(unsigned, require_signed=True)["ok"] is False
    assert signed["manifest_sha256"] == unsigned["manifest_sha256"]
    assert signed["signature"]["signed"] is True and signed["signature"]["kind"] == "hmac-sha256"
    assert len(signed["signature"]["value"]) == 64
    assert key not in json.dumps(signed)
    verified = verify_experiment_manifest(signed, signing_key=key)
    assert verified["ok"] is True and verified["signature_status"] == "verified"
    missing_key = verify_experiment_manifest(signed)
    assert missing_key["ok"] is False and missing_key["signature_status"] == "key_required"
    wrong_key = verify_experiment_manifest(signed, signing_key="w" * 32)
    assert wrong_key["ok"] is False and wrong_key["signature_status"] == "invalid"
    tampered = json.loads(json.dumps(signed))
    tampered["runs"][0]["name"] = "tampered"
    assert verify_experiment_manifest(tampered, signing_key=key)["reason"].startswith("Manifest digest mismatch")
    rehashed_only = json.loads(json.dumps(tampered))
    from copilot_rag_benchmark.util import sha256_text

    rehashed_only["manifest_sha256"] = sha256_text(
        canonical_json({
            key_name: value for key_name, value in rehashed_only.items()
            if key_name not in {"generated_at_utc", "manifest_sha256", "signature"}
        })
    )
    assert verify_experiment_manifest(rehashed_only, signing_key=key)["signature_status"] == "invalid"
    with pytest.raises(ConfigError, match="at least 32"):
        sign_experiment_manifest(unsigned, "short")
    assert verify_experiment_manifest({"schema": "other"})["ok"] is False


def test_experiment_manifest_cli_sign_and_verify(workspace, run_local, tmp_path) -> None:
    run_id = run_local(name="cli signed lineage", bootstrap_samples=5)["run_id"]
    runner = CliRunner()
    output = tmp_path / "manifest.json"
    key_env = {"TEST_MANIFEST_SIGNING_KEY": "z" * 40}
    exported = runner.invoke(
        app,
        [
            "-w", str(workspace.root), "experiment-export", run_id, "--output", str(output),
            "--sign", "--signing-key-env", "TEST_MANIFEST_SIGNING_KEY", "--json",
        ],
        env=key_env,
    )
    assert exported.exit_code == 0, exported.output
    receipt = json.loads(exported.output)
    assert receipt["signed"] is True and receipt["signature_kind"] == "hmac-sha256"
    assert "z" * 40 not in output.read_text()
    verified = runner.invoke(
        app,
        [
            "experiment-verify", str(output), "--signing-key-env", "TEST_MANIFEST_SIGNING_KEY",
            "--require-signed", "--json",
        ],
        env=key_env,
    )
    assert verified.exit_code == 0, verified.output
    assert json.loads(verified.output)["signature_status"] == "verified"
    wrong = runner.invoke(
        app, ["experiment-verify", str(output), "--signing-key-env", "TEST_MANIFEST_SIGNING_KEY", "--json"],
        env={"TEST_MANIFEST_SIGNING_KEY": "q" * 40},
    )
    assert wrong.exit_code == 2 and "HMAC signature mismatch" in wrong.output
    missing = runner.invoke(
        app,
        [
            "-w", str(workspace.root), "experiment-export", run_id, "--output", str(tmp_path / "unsigned.json"),
            "--sign", "--signing-key-env", "MISSING_KEY", "--json",
        ],
    )
    assert missing.exit_code == 2 and "never printed" in missing.output

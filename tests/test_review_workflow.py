"""Regression tests for independent documentation/workflow review findings."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from copilot_rag_benchmark.cli import app
from copilot_rag_benchmark.datasets import DatasetStore
from copilot_rag_benchmark.synthetic import generate_synthetic_dataset
from copilot_rag_benchmark.workspace import Workspace


def test_workspace_diagnostics_does_not_create_a_missing_default_workspace(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path / "not-yet-created")
    diagnostics = workspace.diagnostics()
    assert diagnostics["exists"] is False
    assert diagnostics["writable"] is True
    assert workspace.root.exists() is False


def test_cli_fixture_run_uses_selected_query_and_still_blocks_unexpressible_filter(
    tmp_path: Path,
) -> None:
    workspace = Workspace(tmp_path / "fixture-workspace")
    workspace.initialize()
    DatasetStore(workspace).save(generate_synthetic_dataset(seed=1234))
    fixtures = workspace.root / "fixtures"
    fixtures.mkdir()
    (fixtures / "copilot.json").write_text(
        json.dumps({"q-procurement-current": {"retrievalHits": []}}), encoding="utf-8"
    )
    base = """name = "Fixture review smoke"
dataset = "synthetic-enterprise"
dataset_version = "1.0.0"
query_ids = [{query}]
k = 5
bootstrap_samples = 10
[[providers]]
provider = "copilot-retrieval"
id = "copilot-fixture"
execution_mode = "fixture"
[providers.settings]
fixture_path = "fixtures/copilot.json"
"""
    runner = CliRunner()
    accepted_config = workspace.root / "fixture-unfiltered.toml"
    accepted_config.write_text(base.format(query='"q-procurement-current"'), encoding="utf-8")
    result = runner.invoke(
        app, ["-w", str(workspace.root), "run", "--config", str(accepted_config), "--json"]
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["ok"] is True
    assert payload["status"] == "completed"
    assert payload["counts"]["completed"] == 1
    assert payload["preflight"]["comparability"]["rankings_allowed"] is False

    blocked_config = workspace.root / "fixture-filtered.toml"
    blocked_config.write_text(base.format(query='"q-device-filter-it"'), encoding="utf-8")
    blocked = runner.invoke(
        app, ["-w", str(workspace.root), "run", "--config", str(blocked_config), "--json"]
    )
    assert blocked.exit_code == 2, blocked.output
    blocked_payload = json.loads(blocked.stdout)
    assert blocked_payload["ok"] is False
    assert blocked_payload["error"]["code"] == "CONFIG_ERROR"
    assert "filter" in " ".join(blocked_payload["preflight"]["blocking_reasons"]).lower()

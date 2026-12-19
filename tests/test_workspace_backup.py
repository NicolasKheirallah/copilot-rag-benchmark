"""Built-in stopped-workspace backup/restore snapshot contracts."""

from __future__ import annotations

import json

import pytest

from copilot_rag_benchmark.errors import ConfigError
from copilot_rag_benchmark.workspace import Workspace
from copilot_rag_benchmark.workspace_backup import backup_workspace, restore_workspace


def test_backup_then_restore_to_fresh_paths_preserves_initialized_data(workspace, tmp_path) -> None:
    backup_path = tmp_path / "snapshot"
    backup = backup_workspace(workspace, backup_path)
    assert backup["ok"] is True and backup["online_snapshot"] is False
    assert backup["destination"] == str(backup_path.resolve())
    assert backup["integrity"]["ok"] is True and backup["integrity"]["schema_supported"] is True
    restored_path = tmp_path / "restored"
    restored = restore_workspace(Workspace(backup_path), restored_path)
    assert restored["ok"] is True and restored["integrity"]["ok"] is True
    assert (restored_path / "config.toml").is_file()
    assert Workspace(restored_path).integrity_report()["table_count"] == backup["integrity"]["table_count"] > 0
    assert not list(tmp_path.glob(".*partial-*"))


def test_backup_refuses_existing_destination_inside_workspace_and_invalid_source(workspace, tmp_path) -> None:
    existing = tmp_path / "exists"
    existing.mkdir()
    with pytest.raises(ConfigError, match="destination already exists"):
        backup_workspace(workspace, existing)
    with pytest.raises(ConfigError, match="outside the source workspace"):
        backup_workspace(workspace, workspace.root / "nested-backup")
    uninitialized = Workspace(tmp_path / "not-a-workspace")
    with pytest.raises(ConfigError, match="source workspace integrity check failed"):
        backup_workspace(uninitialized, tmp_path / "would-be-backup")


def test_backup_and_restore_refuse_database_only_snapshot_missing_config(workspace, tmp_path) -> None:
    backup_path = tmp_path / "snapshot-missing-config"
    backup_workspace(workspace, backup_path)
    (backup_path / "config.toml").unlink()
    report = Workspace(backup_path).integrity_report()
    assert report["ok"] is True and report["config_present"] is False
    with pytest.raises(ConfigError, match="config.toml is missing"):
        backup_workspace(Workspace(backup_path), tmp_path / "would-copy-incomplete")
    with pytest.raises(ConfigError, match="config.toml is missing"):
        restore_workspace(Workspace(backup_path), tmp_path / "would-restore-incomplete")
    assert not (tmp_path / "would-copy-incomplete").exists()
    assert not (tmp_path / "would-restore-incomplete").exists()


def test_restore_refuses_existing_destination_and_invalid_backup(workspace, tmp_path) -> None:
    backup_path = tmp_path / "snapshot-for-restore"
    backup_workspace(workspace, backup_path)
    existing = tmp_path / "restore-exists"
    existing.mkdir()
    with pytest.raises(ConfigError, match="destination already exists"):
        restore_workspace(Workspace(backup_path), existing)
    invalid = tmp_path / "invalid-backup"
    invalid.mkdir()
    with pytest.raises(ConfigError, match="source workspace integrity check failed"):
        restore_workspace(Workspace(invalid), tmp_path / "no-restore")


def test_backup_and_restore_cli_json_receipts(workspace, tmp_path) -> None:
    from typer.testing import CliRunner

    from copilot_rag_benchmark.cli import app

    runner = CliRunner()
    backup_path = tmp_path / "cli-backup"
    response = runner.invoke(app, ["-w", str(workspace.root), "backup", str(backup_path), "--json"])
    assert response.exit_code == 0, response.output
    assert json.loads(response.stdout)["integrity"]["ok"] is True
    restored_path = tmp_path / "cli-restored"
    response = runner.invoke(app, ["restore", str(backup_path), str(restored_path), "--json"])
    assert response.exit_code == 0, response.output
    assert json.loads(response.stdout)["integrity"]["ok"] is True

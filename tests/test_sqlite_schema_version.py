"""Fail-closed SQLite workspace schema-version guard."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from copilot_rag_benchmark.errors import ConfigError
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.workspace import SQLITE_SCHEMA_VERSION, Workspace

EXPECTED_TABLES = {
    "runs",
    "run_items",
    "run_events",
    "run_leases",
    "answer_evaluations",
    "judge_evaluations",
    "api_idempotency",
    "annotation_reviews",
    "judge_overrides",
}


def _connect(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    return connection


def _objects(path: Path) -> set[str]:
    with _connect(path) as connection:
        rows = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    return {str(row["name"]) for row in rows}


def test_fresh_store_sets_schema_version_tables_and_wal(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path / "fresh")
    with RunStore(workspace):
        pass
    with _connect(workspace.database_path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == SQLITE_SCHEMA_VERSION
        assert connection.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
    assert _objects(workspace.database_path) == EXPECTED_TABLES


def test_zero_version_database_with_no_objects_is_initialized(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path / "empty-db")
    workspace.root.mkdir()
    with _connect(workspace.database_path):
        pass
    with RunStore(workspace):
        pass
    with _connect(workspace.database_path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == SQLITE_SCHEMA_VERSION
    assert _objects(workspace.database_path) == EXPECTED_TABLES


def test_zero_version_database_with_existing_objects_is_refused_without_adoption(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path / "unversioned")
    workspace.root.mkdir()
    with _connect(workspace.database_path) as connection:
        connection.execute("CREATE TABLE runs (id TEXT PRIMARY KEY)")
    with pytest.raises(ConfigError, match="unversioned schema"):
        RunStore(workspace)
    with _connect(workspace.database_path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 0
    assert _objects(workspace.database_path) == {"runs"}


@pytest.mark.parametrize(
    "version, message",
    [
        (SQLITE_SCHEMA_VERSION + 1, "newer than this build"),
        (99, "newer than this build"),
        (-1, "invalid schema version"),
    ],
)
def test_unsupported_schema_versions_fail_closed_and_are_not_restamped(
    tmp_path: Path, version: int, message: str
) -> None:
    workspace = Workspace(tmp_path / f"unsupported-{version}")
    with RunStore(workspace):
        pass
    with _connect(workspace.database_path) as connection:
        connection.execute(f"PRAGMA user_version = {version}")
    with pytest.raises(ConfigError, match=message):
        RunStore(workspace)
    with _connect(workspace.database_path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == version
    assert _objects(workspace.database_path) == EXPECTED_TABLES


def test_initialize_refuses_future_database_before_writing_config_or_marker(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path / "future-init")
    workspace.ensure()
    with RunStore(workspace):
        pass
    marker = workspace.root / ".workspace.json"
    assert not workspace.config_path.exists() and not marker.exists()
    with _connect(workspace.database_path) as connection:
        connection.execute(f"PRAGMA user_version = {SQLITE_SCHEMA_VERSION + 1}")
    with pytest.raises(ConfigError, match="newer than this build"):
        workspace.initialize()
    assert not workspace.config_path.exists()
    assert not marker.exists()


def test_failed_fresh_schema_script_rolls_back_all_objects_and_can_retry(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import copilot_rag_benchmark.store as store_module

    workspace = Workspace(tmp_path / "rollback-fresh")
    good_schema = store_module.SCHEMA
    monkeypatch.setattr(store_module, "SCHEMA", good_schema + "\nCREATE TABLE broken (id INTEGER;\n")
    with pytest.raises(sqlite3.Error):
        RunStore(workspace)
    assert _objects(workspace.database_path) == set()
    with _connect(workspace.database_path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == 0
    monkeypatch.setattr(store_module, "SCHEMA", good_schema)
    with RunStore(workspace):
        pass
    assert _objects(workspace.database_path) == EXPECTED_TABLES


def test_failed_current_version_ddl_rolls_back_partial_table_and_keeps_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import copilot_rag_benchmark.store as store_module

    workspace = Workspace(tmp_path / "rollback-current")
    with RunStore(workspace):
        pass
    good_schema = store_module.SCHEMA
    monkeypatch.setattr(
        store_module,
        "SCHEMA",
        "CREATE TABLE should_not_persist (id INTEGER);\nCREATE TABLE broken (id INTEGER;\n",
    )
    with pytest.raises(sqlite3.Error):
        RunStore(workspace)
    assert _objects(workspace.database_path) == EXPECTED_TABLES
    with _connect(workspace.database_path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == SQLITE_SCHEMA_VERSION
    monkeypatch.setattr(store_module, "SCHEMA", good_schema)
    with RunStore(workspace):
        pass


def test_v1_database_migrates_additively_to_current_without_losing_runs(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path / "v1-migration")
    with RunStore(workspace):
        pass
    # Recreate the v1 shape by dropping the v2-only lease table and stamping 1.
    with _connect(workspace.database_path) as connection:
        connection.execute("DROP TABLE run_leases")
        connection.execute("DROP TABLE api_idempotency")
        connection.execute("DROP TABLE annotation_reviews")
        connection.execute("DROP TABLE judge_overrides")
        connection.execute("PRAGMA user_version = 1")
    with RunStore(workspace):
        pass
    with _connect(workspace.database_path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == SQLITE_SCHEMA_VERSION
    assert _objects(workspace.database_path) == EXPECTED_TABLES


def test_v2_database_migrates_additively_to_v3_preserving_a_run(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path / "v2-migration")
    with RunStore(workspace):
        pass
    with _connect(workspace.database_path) as connection:
        connection.execute(
            "INSERT INTO runs(id, name, config_json, environment_json, status, created_at, updated_at) "
            "VALUES ('kept-run', 'Kept run', '{}', '{}', 'pending', '2026-12-19', '2026-12-19')"
        )
        connection.execute("DROP TABLE api_idempotency")
        connection.execute("DROP TABLE annotation_reviews")
        connection.execute("DROP TABLE judge_overrides")
        connection.execute("PRAGMA user_version = 2")
    with RunStore(workspace):
        pass
    with _connect(workspace.database_path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == SQLITE_SCHEMA_VERSION
        assert connection.execute("SELECT id FROM runs WHERE id = 'kept-run'").fetchone()[0] == "kept-run"
    assert _objects(workspace.database_path) == EXPECTED_TABLES


def test_v3_database_migrates_additively_to_current_without_losing_runs(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path / "v3-migration")
    with RunStore(workspace):
        pass
    with _connect(workspace.database_path) as connection:
        connection.execute(
            "INSERT INTO runs(id, name, config_json, environment_json, status, created_at, updated_at) "
            "VALUES ('kept-v3-run', 'Kept v3 run', '{}', '{}', 'pending', '2026-12-19', '2026-12-19')"
        )
        connection.execute("DROP TABLE judge_overrides")
        connection.execute("PRAGMA user_version = 3")
    with RunStore(workspace):
        pass
    with _connect(workspace.database_path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == SQLITE_SCHEMA_VERSION
        assert connection.execute("SELECT id FROM runs WHERE id = 'kept-v3-run'").fetchone()[0] == "kept-v3-run"
    assert _objects(workspace.database_path) == EXPECTED_TABLES


def test_v4_database_migrates_additively_to_current_without_losing_runs(tmp_path: Path) -> None:
    workspace = Workspace(tmp_path / "v4-migration")
    with RunStore(workspace):
        pass
    with _connect(workspace.database_path) as connection:
        connection.execute(
            "INSERT INTO runs(id, name, config_json, environment_json, status, created_at, updated_at) "
            "VALUES ('kept-v4-run', 'Kept v4 run', '{}', '{}', 'pending', '2026-12-19', '2026-12-19')"
        )
        connection.execute("DROP TABLE judge_overrides")
        connection.execute("PRAGMA user_version = 4")
    with RunStore(workspace):
        pass
    with _connect(workspace.database_path) as connection:
        assert connection.execute("PRAGMA user_version").fetchone()[0] == SQLITE_SCHEMA_VERSION
        assert connection.execute("SELECT id FROM runs WHERE id = 'kept-v4-run'").fetchone()[0] == "kept-v4-run"
    assert _objects(workspace.database_path) == EXPECTED_TABLES

"""Filesystem layout and SQLite lifecycle for a local workspace."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any

from . import __version__
from .config import DEFAULT_CONFIG_TOML, WorkspaceConfig, load_workspace_config
from .errors import ConfigError
from .util import atomic_write_text, ensure_within, utc_now_iso

SQLITE_SCHEMA_VERSION = 3


class Workspace:
    """A local-first workspace root. Nothing here requires a cloud service."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).expanduser().resolve()

    @property
    def config_path(self) -> Path:
        return self.root / "config.toml"

    @property
    def database_path(self) -> Path:
        return self.root / "benchmark.sqlite3"

    @property
    def datasets_dir(self) -> Path:
        return self.root / "datasets"

    @property
    def runs_dir(self) -> Path:
        return self.root / "runs"

    @property
    def exports_dir(self) -> Path:
        return self.root / "exports"

    @property
    def indexes_dir(self) -> Path:
        return self.root / "indexes"

    @property
    def logs_dir(self) -> Path:
        return self.root / "logs"

    def ensure(self) -> Workspace:
        self.root.mkdir(parents=True, exist_ok=True)
        for directory in (
            self.datasets_dir,
            self.runs_dir,
            self.exports_dir,
            self.indexes_dir,
            self.logs_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)
        return self

    def initialize(self) -> Workspace:
        """Create a workspace without overwriting existing user data.

        The store schema guard runs before config/marker writes, so a database
        from a newer or unmigrated schema cannot cause partial setup metadata.
        """

        self.ensure()
        from .store import RunStore

        RunStore(self).close()
        if not self.config_path.exists():
            atomic_write_text(self.config_path, DEFAULT_CONFIG_TOML)
        marker = self.root / ".workspace.json"
        if not marker.exists():
            import json

            atomic_write_text(
                marker,
                json.dumps(
                    {"product": "copilot-rag-benchmark", "version": __version__, "created_at": utc_now_iso()},
                    indent=2,
                )
                + "\n",
            )
        return self

    def config(self) -> WorkspaceConfig:
        return load_workspace_config(self.root)

    def require_initialized(self) -> Workspace:
        if not self.root.exists() or not self.database_path.exists():
            raise ConfigError(
                f"Workspace is not initialized: {self.root}. Run 'copilot-rag-benchmark init' first."
            )
        return self

    def dataset_version_dir(self, dataset_id: str, version: str) -> Path:
        candidate = self.datasets_dir / dataset_id / version
        try:
            return ensure_within(self.root, candidate)
        except ValueError as exc:
            raise ConfigError(str(exc)) from exc

    def relative(self, path: Path) -> str:
        try:
            return path.resolve().relative_to(self.root).as_posix()
        except ValueError:
            return str(path.resolve())

    def integrity_report(self) -> dict[str, Any]:
        """Read-only SQLite integrity/schema audit; never migrates or repairs."""
        report: dict[str, Any] = {
            "workspace": str(self.root),
            "database": str(self.database_path),
            "exists": self.database_path.exists(),
            "config_present": self.config_path.exists(),
            "ok": False,
        }
        if not self.database_path.exists():
            report["error"] = "Workspace database not found. Run 'copilot-rag-benchmark init' first."
            return report
        try:
            connection = sqlite3.connect(
                f"{self.database_path.as_uri()}?mode=ro", uri=True, timeout=5
            )
            connection.row_factory = sqlite3.Row
            try:
                version = int(connection.execute("PRAGMA user_version").fetchone()[0])
                integrity = [str(row[0]) for row in connection.execute("PRAGMA integrity_check")]
                foreign_key_rows = connection.execute("PRAGMA foreign_key_check").fetchall()
                table_count = int(
                    connection.execute(
                        "SELECT COUNT(*) FROM sqlite_master WHERE type IN ('table','view') "
                        "AND name NOT LIKE 'sqlite_%'"
                    ).fetchone()[0]
                )
                journal_mode = str(connection.execute("PRAGMA journal_mode").fetchone()[0])
            finally:
                connection.close()
        except sqlite3.DatabaseError as exc:
            report["error"] = f"SQLite audit failed: {exc}"
            return report
        supported = 1 <= version <= SQLITE_SCHEMA_VERSION
        report.update(
            {
                "schema_version": version,
                "schema_expected": SQLITE_SCHEMA_VERSION,
                "schema_supported": supported,
                "integrity_check": integrity,
                "integrity_ok": integrity == ["ok"],
                "foreign_key_violations": len(foreign_key_rows),
                "foreign_keys_ok": not foreign_key_rows,
                "table_count": table_count,
                "journal_mode": journal_mode,
                "ok": supported and integrity == ["ok"] and not foreign_key_rows,
            }
        )
        return report

    def diagnostics(self) -> dict[str, object]:
        result: dict[str, object] = {
            "workspace": str(self.root),
            "exists": self.root.exists(),
            "initialized": self.database_path.exists(),
            "config_present": self.config_path.exists(),
            "sqlite_version": sqlite3.sqlite_version,
            "writable": False,
            "issues": [],
        }
        issues = result["issues"]
        assert isinstance(issues, list)
        if self.root.exists():
            if not self.root.is_dir():
                issues.append("Workspace path exists but is not a directory")
            else:
                try:
                    probe = self.root / ".write-probe"
                    probe.write_text("", encoding="utf-8")
                    probe.unlink()
                    result["writable"] = True
                except OSError as exc:
                    issues.append(f"Workspace is not writable: {exc}")
            if not self.config_path.exists():
                issues.append("config.toml is absent; defaults will be used after init")
        else:
            # Diagnostics must not create the default workspace as a side
            # effect. If it does not exist, report whether its nearest existing
            # ancestor is writable; `init` will create the directory later.
            ancestor = self.root.parent
            while not ancestor.exists() and ancestor != ancestor.parent:
                ancestor = ancestor.parent
            result["writable"] = bool(ancestor.exists() and os.access(ancestor, os.W_OK))
            if not result["writable"]:
                issues.append(f"Workspace parent is not writable: {ancestor}")
        return result


def seed_demo_dataset(workspace: Workspace, *, seed: int = 20260717) -> dict[str, Any]:
    """Ensure the deterministic synthetic dataset exists; never overwrite it."""

    from .datasets import DatasetStore
    from .errors import NotFoundError
    from .synthetic import generate_synthetic_dataset

    store = DatasetStore(workspace)
    try:
        manifest = store.resolve_manifest("synthetic-enterprise", "1.0.0")
        created = False
    except NotFoundError:
        manifest = store.save(generate_synthetic_dataset(seed=seed))
        created = True
    return {
        "demo_dataset": f"{manifest.id}@{manifest.version}",
        "demo_created": created,
        "demo_synthetic": True,
        "demo_seed": seed,
    }


def bootstrap_workspace(workspace: Workspace, *, seed_demo: bool = True, seed: int = 20260717) -> dict[str, Any]:
    """Initialize a workspace and optionally ensure its deterministic synthetic dataset.

    Shared by the CLI init command and the authenticated loopback onboarding
    route. Existing workspace data is never overwritten; seeding checks for the
    known synthetic dataset first.
    """

    existed = workspace.database_path.exists()
    workspace.initialize()
    payload: dict[str, Any] = {
        "ok": True,
        "workspace": str(workspace.root),
        "initialized": True,
        "was_existing": existed,
        "version": __version__,
    }
    if seed_demo:
        payload.update(seed_demo_dataset(workspace, seed=seed))
    return payload

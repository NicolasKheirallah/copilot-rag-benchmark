"""Stopped-workspace snapshot and restore commands built around sibling-temp copies."""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path
from typing import Any

from .errors import ConfigError
from .workspace import Workspace


def _checked_snapshot(source: Workspace, destination: Path, operation: str) -> dict[str, Any]:
    source_report = source.integrity_report()
    if not source_report.get("ok"):
        raise ConfigError(
            f"Refusing {operation}: source workspace integrity check failed: "
            f"{source_report.get('error') or 'see integrity details'}"
        )
    if not source_report.get("config_present"):
        raise ConfigError(
            f"Refusing {operation}: source workspace config.toml is missing; "
            "use a complete workspace directory, not only its database."
        )
    for label, path in (("config.toml", source.config_path), ("benchmark.sqlite3", source.database_path)):
        if path.is_symlink() or not path.is_file():
            raise ConfigError(
                f"Refusing {operation}: workspace {label} must be a regular file inside the workspace (not a symlink)."
            )
    try:
        source.config()
    except ConfigError as exc:
        raise ConfigError(f"Refusing {operation}: invalid workspace config.toml: {exc}") from exc
    destination = destination.expanduser().resolve()
    if destination.exists():
        raise ConfigError(f"Refusing {operation}: destination already exists: {destination}")
    if destination == source.root or source.root in destination.parents:
        raise ConfigError(f"Refusing {operation}: destination must be outside the source workspace.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp = destination.parent / f".{destination.name}.partial-{uuid.uuid4().hex}"
    try:
        shutil.copytree(source.root, temp, symlinks=True)
        verified = Workspace(temp).integrity_report()
        if not verified.get("ok"):
            raise ConfigError(
                f"{operation.capitalize()} snapshot failed integrity verification: "
                f"{verified.get('error') or 'see integrity details'}"
            )
        temp.rename(destination)
    except Exception as exc:
        shutil.rmtree(temp, ignore_errors=True)
        if isinstance(exc, ConfigError):
            raise
        raise ConfigError(f"{operation.capitalize()} failed: {exc}") from exc
    return {
        "ok": True,
        "operation": operation,
        "source": str(source.root),
        "destination": str(destination),
        "integrity": verified,
        "atomic_commit": "sibling-temp copy renamed into a fresh destination path",
        "online_snapshot": False,
        "writer_requirement": "All writers using the source workspace must be stopped; SQLite is not copied online.",
    }


def backup_workspace(workspace: Workspace, destination: Path) -> dict[str, Any]:
    """Copy an initialized stopped workspace to a fresh path, verify it, then rename."""
    return _checked_snapshot(workspace, destination, "backup")


def restore_workspace(backup: Workspace, destination: Path) -> dict[str, Any]:
    """Copy a verified backup to a fresh destination, verify it, then rename."""
    return _checked_snapshot(backup, destination, "restore")

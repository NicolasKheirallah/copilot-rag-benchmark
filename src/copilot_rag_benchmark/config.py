"""Workspace configuration and run-config file loading."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from .errors import ConfigError

DEFAULT_WORKSPACE_DIRNAME = ".copilot-rag-benchmark"


class DefaultsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    k: int = Field(default=10, ge=1, le=1000)
    concurrency: int = Field(default=2, ge=1, le=32)
    max_retries: int = Field(default=2, ge=0, le=10)
    bootstrap_samples: int = Field(default=1000, ge=0, le=20000)


class PrivacyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    store_raw_responses: bool = True
    allow_external_content_upload: bool = False
    allow_network_in_doctor: bool = False


class WorkspaceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = "default"
    defaults: DefaultsConfig = Field(default_factory=DefaultsConfig)
    privacy: PrivacyConfig = Field(default_factory=PrivacyConfig)


DEFAULT_CONFIG_TOML = """# Copilot RAG Benchmark workspace configuration.
# Secrets are never stored in this file.
name = "default"

[defaults]
k = 10
concurrency = 2
max_retries = 2
bootstrap_samples = 1000

[privacy]
store_raw_responses = true
# Never upload benchmark content to an external evaluator without explicit opt-in.
allow_external_content_upload = false
allow_network_in_doctor = false
"""


def default_workspace(explicit: str | Path | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    from_env = os.environ.get("COPILOT_RAG_BENCHMARK_HOME")
    if from_env:
        return Path(from_env).expanduser().resolve()
    return (Path.cwd() / DEFAULT_WORKSPACE_DIRNAME).resolve()


def load_workspace_config(workspace: Path) -> WorkspaceConfig:
    path = workspace / "config.toml"
    if not path.exists():
        return WorkspaceConfig()
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, OSError) as exc:
        raise ConfigError(f"Invalid workspace config at {path}: {exc}") from exc
    try:
        return WorkspaceConfig.model_validate(raw)
    except Exception as exc:
        raise ConfigError(f"Invalid workspace config at {path}: {exc}") from exc


def require_external_content_upload(root: str | Path) -> None:
    """Enforce the workspace-level opt-in before any outbound model call."""

    config = load_workspace_config(Path(root))
    if not config.privacy.allow_external_content_upload:
        raise ConfigError(
            "External content upload is disabled by workspace privacy policy. Set "
            "privacy.allow_external_content_upload=true in config.toml only after reviewing "
            "the destination endpoint's data handling; per-request consent is still required."
        )


def load_toml(path: str | Path) -> dict[str, Any]:
    target = Path(path)
    try:
        return tomllib.loads(target.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError(f"Configuration file not found: {target}") from exc
    except (tomllib.TOMLDecodeError, OSError) as exc:
        raise ConfigError(f"Could not read configuration file {target}: {exc}") from exc

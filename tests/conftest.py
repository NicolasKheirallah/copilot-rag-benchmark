"""Shared fixtures for the local benchmark test suite."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from copilot_rag_benchmark.config import DEFAULT_CONFIG_TOML
from copilot_rag_benchmark.datasets import DatasetStore, content_sha256
from copilot_rag_benchmark.models import DatasetBundle, RunConfig
from copilot_rag_benchmark.providers import default_provider_config
from copilot_rag_benchmark.runner import run_benchmark
from copilot_rag_benchmark.store import RunStore
from copilot_rag_benchmark.synthetic import generate_synthetic_dataset
from copilot_rag_benchmark.workspace import Workspace


@pytest.fixture
def workspace(tmp_path: Path) -> Workspace:
    ws = Workspace(tmp_path / "workspace")
    ws.initialize()
    # Test workspaces opt in to the consent-gated outbound paths; production
    # defaults remain allow_external_content_upload=false.
    ws.config_path.write_text(
        DEFAULT_CONFIG_TOML.replace(
            "allow_external_content_upload = false",
            "allow_external_content_upload = true",
        ),
        encoding="utf-8",
    )
    DatasetStore(ws).save(generate_synthetic_dataset(seed=1234))
    return ws


@pytest.fixture
def bundle(workspace: Workspace) -> DatasetBundle:
    return DatasetStore(workspace).load("synthetic-enterprise", "1.0.0")


@pytest.fixture
def config_factory(bundle: DatasetBundle) -> Callable[..., RunConfig]:
    def make_config(
        *,
        keys: tuple[str, ...] = ("local-bm25",),
        providers: list[Any] | None = None,
        **overrides: Any,
    ) -> RunConfig:
        values: dict[str, Any] = {
            "name": "Test benchmark",
            "dataset_id": bundle.manifest.id,
            "dataset_version": bundle.manifest.version,
            "dataset_sha256": content_sha256(bundle),
            "providers": providers
            if providers is not None
            else [default_provider_config(key) for key in keys],
            "k": 5,
            "concurrency": 1,
            "max_retries": 1,
            "backoff_seconds": 0.0,
            "timeout_seconds": 2.0,
            "bootstrap_samples": 100,
            "seed": 20260717,
            "store_raw_responses": True,
        }
        values.update(overrides)
        return RunConfig(**values)

    return make_config


@pytest.fixture
def run_local(workspace: Workspace, bundle: DatasetBundle, config_factory: Callable[..., RunConfig]):
    """Execute a real local benchmark and return its id and executor result."""

    def run(
        *,
        keys: tuple[str, ...] = ("local-bm25",),
        config: RunConfig | None = None,
        **overrides: Any,
    ) -> dict[str, Any]:
        chosen = config or config_factory(keys=keys, **overrides)
        with RunStore(workspace) as store:
            result = run_benchmark(store=store, workspace=workspace, bundle=bundle, config=chosen)
        result["config"] = chosen
        return result

    return run

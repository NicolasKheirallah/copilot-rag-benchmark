"""Dataset manifest schema-version enforcement."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from copilot_rag_benchmark.datasets import DatasetStore
from copilot_rag_benchmark.errors import DatasetValidationError
from copilot_rag_benchmark.models import DatasetManifest
from copilot_rag_benchmark.workspace import Workspace


def test_dataset_manifest_defaults_to_current_schema_version() -> None:
    manifest = DatasetManifest(id="example", version="1.0.0", name="Example")
    assert manifest.schema_version == "1.0"


def test_dataset_manifest_rejects_unknown_schema_version_directly() -> None:
    with pytest.raises(ValidationError, match="unsupported dataset manifest schema version"):
        DatasetManifest(id="example", version="1.0.0", name="Example", schema_version="2.0")


def test_dataset_store_rejects_manifest_from_a_future_schema_version(workspace: Workspace) -> None:
    manifest_path: Path = workspace.datasets_dir / "synthetic-enterprise" / "1.0.0" / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["schema_version"] == "1.0"
    manifest["schema_version"] = "2.0"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(DatasetValidationError, match="unsupported dataset manifest schema version"):
        DatasetStore(workspace).load("synthetic-enterprise", "1.0.0")


def test_package_schema_version_reexport_matches_models_constant() -> None:
    import copilot_rag_benchmark
    from copilot_rag_benchmark.models import SCHEMA_VERSION

    assert copilot_rag_benchmark.SCHEMA_VERSION == SCHEMA_VERSION == "1.0"

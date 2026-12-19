"""Validation for the checked-in local build provenance snapshot."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_local_build_provenance_schema_and_input_hashes_match() -> None:
    path = ROOT / "docs/audit/BUILD_PROVENANCE_2026-12-19.json"
    payload = json.loads(path.read_text())
    assert payload["schema"] == "copilot-rag-benchmark-local-build-provenance-v1"
    assert payload["project"] == {"name": "copilot-rag-benchmark", "version": "0.1.0"}
    assert payload["release_status"] == {
        "kind": "local-unpublished-unsigned-build",
        "published": False,
        "signed": False,
        "attestation": "none: hashes alone are not an authenticated build provenance claim",
    }
    assert payload["build_commands"] == ["uv build", "pnpm --dir apps/app build"]
    assert payload["source_revision"]["git_head"] == "e877ffcd237ae94e150b94f389a37da88385016a"
    assert re.fullmatch(r"[a-f0-9]{40}", payload["source_revision"]["git_tree"])
    assert datetime.fromisoformat(payload["recorded_at_utc"]).tzinfo is not None
    assert payload["toolchain"]["project_python"] == "Python 3.11.15"
    assert len(payload["inputs"]) >= 9 and len(payload["build_outputs"]) >= 21
    for record in payload["inputs"]:
        assert re.fullmatch(r"[a-f0-9]{64}", record["sha256"])
        candidate = ROOT / record["path"]
        assert candidate.is_file()
        assert hashlib.sha256(candidate.read_bytes()).hexdigest() == record["sha256"]
        assert candidate.stat().st_size == record["bytes"]
    outputs = {record["path"] for record in payload["build_outputs"]}
    assert "dist/copilot_rag_benchmark-0.1.0-py3-none-any.whl" in outputs
    assert "dist/copilot_rag_benchmark-0.1.0.tar.gz" in outputs
    assert "apps/app/dist/index.html" in outputs
    assert any(limitation.startswith("This is a local point-in-time hash record") for limitation in payload["limitations"])

"""Consistency checks for the consolidated third-party licence inventory."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_third_party_notice_index_covers_all_inventoried_packages_and_states_limits() -> None:
    text = (ROOT / "THIRD_PARTY_NOTICES.md").read_text()
    node = json.loads((ROOT / "docs/compliance/licenses/node-licenses.json").read_text())
    python = json.loads((ROOT / "docs/compliance/licenses/python-runtime.json").read_text())
    assert "not a legal notice bundle" in text
    assert "8 explicitly unresolved package versions" in text
    assert "neither SBOM is signed" in text
    assert "compound expressions still require legal review" in text
    assert "RAG-SEC-016 remains Partial" not in text
    for item in node["packages"]:
        for version in item["versions"]:
            assert f"{item['name']}@{version}" in text
    for item in python["distributions"]:
        assert f"`{item['name']}`" in text
    assert "287 package entries / 292 name-version pairs" in text
    assert "23 installed distributions" in text

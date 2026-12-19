"""Checked-in third-party licence text bundle and Node SBOM remain internally consistent."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_licence_bundle_manifest_matches_text_and_inventories() -> None:
    manifest = json.loads((ROOT / "docs/compliance/licenses/LICENSE_BUNDLE_2026-12-19.json").read_text())
    bundle = (ROOT / "THIRD_PARTY_LICENSES.txt").read_bytes()
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text()
    assert manifest["bundle_bytes"] == len(bundle)
    assert manifest["bundle_sha256"] == hashlib.sha256(bundle).hexdigest()
    assert manifest["counts"] == {"entries": 306, "missing": 8}
    assert manifest["scope_limits"] and "not legal review" in manifest["scope_limits"][0]
    assert not any(entry["name"] == "copilot-rag-benchmark" for entry in manifest["entries"])
    assert manifest["bundle_sha256"] in notices
    assert "8 explicitly unresolved package versions" in notices
    text = bundle.decode("utf-8")
    file_count = 0
    for entry in manifest["entries"]:
        assert entry["files"]
        assert f"package: {entry['name']}@{entry['version']}" in text
        for file in entry["files"]:
            file_count += 1
            assert f"sha256 {file['sha256']}" in text
    assert file_count == 317
    assert all(item["ecosystem"] == "npm" for item in manifest["missing"])
    assert {item["name"] for item in manifest["missing"]} == {
        "@esbuild/darwin-arm64", "@fluentui/react-icons", "embla-carousel",
        "embla-carousel-autoplay", "embla-carousel-fade", "saxes", "stackback", "victory-vendor",
    }
    node = json.loads((ROOT / "docs/compliance/licenses/node-licenses.json").read_text())
    expected_node = {
        (item["name"], version) for item in node["packages"] for version in item["versions"]
    }
    represented_node = {
        (entry["name"], entry["version"])
        for entry in [*manifest["entries"], *manifest["missing"]]
        if entry["ecosystem"] == "npm"
    }
    assert represented_node == expected_node
    assert len(expected_node) == 292


def test_node_sbom_covers_every_reported_npm_pair_without_claiming_integrity() -> None:
    bom = json.loads((ROOT / "docs/compliance/sboms/node-20.cdx.json").read_text())
    inventory = json.loads((ROOT / "docs/compliance/licenses/node-licenses.json").read_text())
    assert bom["bomFormat"] == "CycloneDX"
    assert bom["specVersion"] == "1.5"
    assert bom["serialNumber"].startswith("urn:uuid:")
    components = bom["components"]
    assert len(components) == 292
    refs = [item["bom-ref"] for item in components]
    assert len(refs) == len(set(refs))
    expected = {(item["name"], version) for item in inventory["packages"] for version in item["versions"]}
    observed = {(item["name"], item["version"]) for item in components}
    assert observed == expected
    by_name = {item["name"]: item["license"] for item in inventory["packages"]}
    for component in components:
        assert component["type"] == "library"
        assert component["purl"] == f"pkg:npm/{component['name']}@{component['version']}"
        expression = by_name[component["name"]]
        if " " in expression:
            assert component["licenses"] == [{"expression": expression}]
        else:
            assert component["licenses"] == [{"license": {"id": expression}}]
        properties = {item["name"]: item["value"] for item in component["properties"]}
        assert properties["crab:evidence:package-integrity"] == "not-present-in-inventory"
    metadata_props = {item["name"]: item["value"] for item in bom["metadata"]["properties"]}
    assert metadata_props["crab:evidence:signed"] == "false"
    assert "component inventory only" in metadata_props["crab:evidence:dependency-edges"]
    assert "not verified" in metadata_props["crab:evidence:integrity-hashes"]
    inventory_sha = hashlib.sha256(
        (ROOT / "docs/compliance/licenses/node-licenses.json").read_bytes()
    ).hexdigest()
    root_props = {
        item["name"]: item["value"]
        for item in bom["metadata"]["component"]["properties"]
    }
    assert root_props["crab:evidence:node-inventory-sha256"] == inventory_sha
    assert "no dependency edges emitted" in root_props["crab:evidence:scope"]

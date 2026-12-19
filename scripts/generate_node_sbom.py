#!/usr/bin/env python3
"""Emit a deterministic CycloneDX 1.5 component inventory for installed Node packages.

The SBOM is derived from pnpm's licence inventory; it does not fetch registry
integrity hashes or attest that installed bytes match upstream tarballs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import uuid
from pathlib import Path
from typing import Any


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="docs/compliance/sboms/node-20.cdx.json")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    inventory_path = root / "docs/compliance/licenses/node-licenses.json"
    raw_inventory = inventory_path.read_bytes()
    inventory: dict[str, Any] = json.loads(raw_inventory)
    components: list[dict[str, Any]] = []
    for item in inventory["packages"]:
        name = str(item["name"])
        expression = str(item.get("license") or "UNKNOWN")
        for version in sorted(item["versions"]):
            component: dict[str, Any] = {
                "type": "library",
                "bom-ref": f"pkg:npm/{name}@{version}",
                "name": name,
                "version": str(version),
                "purl": f"pkg:npm/{name}@{version}",
                "licenses": (
                    [{"expression": expression}]
                    if " " in expression
                    else [{"license": {"id": expression}}]
                    if expression != "UNKNOWN"
                    else []
                ),
                "properties": [
                    {"name": "crab:evidence:license-metadata-source", "value": "pnpm licenses list --json"},
                    {"name": "crab:evidence:package-integrity", "value": "not-present-in-inventory"},
                ],
            }
            if item.get("author"):
                component["author"] = str(item["author"])
            if item.get("homepage"):
                component["externalReferences"] = [
                    {"type": "website", "url": str(item["homepage"])}
                ]
            components.append(component)
    components.sort(key=lambda row: (str(row["name"]).lower(), str(row["version"])))
    digest = hashlib.sha256(json.dumps(components, sort_keys=True).encode()).hexdigest()
    uuid_value = uuid.UUID(hex=digest[:32])
    bom = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{uuid_value}",
        "version": 1,
        "metadata": {
            "timestamp": f"{inventory['generated_on']}T00:00:00Z",
            "tools": {
                "components": [
                    {
                        "type": "application",
                        "name": "copilot-rag-benchmark-node-sbom-generator",
                        "version": "1.0.0",
                    }
                ]
            },
            "component": {
                "type": "application",
                "name": "copilot-rag-benchmark-ui",
                "version": "0.1.0",
                "properties": [
                    {"name": "crab:evidence:node-inventory-sha256", "value": hashlib.sha256(raw_inventory).hexdigest()},
                    {
                        "name": "crab:evidence:scope",
                        "value": "installed Node package inventory from pnpm licence metadata; no dependency edges emitted",
                    },
                ],
            },
            "properties": [
                {"name": "crab:evidence:integrity-hashes", "value": "absent; components not verified against upstream registry"},
                {"name": "crab:evidence:signed", "value": "false"},
                {
                    "name": "crab:evidence:dependency-edges",
                    "value": "not emitted; this SBOM is a component inventory only and cannot answer dependency paths",
                },
            ],
        },
        "components": components,
    }
    output = root / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(bom, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {args.output}: {len(components)} npm components, sha256 {hashlib.sha256(output.read_bytes()).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

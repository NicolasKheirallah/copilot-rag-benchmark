#!/usr/bin/env python3
"""Render a consolidated third-party inventory; this is not a legal notice bundle."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path


def _cell(value: object) -> str:
    return str(value).replace("|", "\\\\|").replace("\n", " ").strip() or "—"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="THIRD_PARTY_NOTICES.md")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    node = json.loads((root / "docs/compliance/licenses/node-licenses.json").read_text())
    python = json.loads((root / "docs/compliance/licenses/python-runtime.json").read_text())
    bundle_manifest_path = root / "docs/compliance/licenses/LICENSE_BUNDLE_2026-12-19.json"
    bundle_manifest = (
        json.loads(bundle_manifest_path.read_text()) if bundle_manifest_path.is_file() else None
    )
    bundle_summary = (
        f"- Companion collected licence/notice text bundle: `THIRD_PARTY_LICENSES.txt` "
        f"({bundle_manifest['counts']['entries']} package versions, {bundle_manifest['bundle_bytes']} bytes, "
        f"sha256 `{bundle_manifest['bundle_sha256']}`), with {bundle_manifest['counts']['missing']} "
        f"explicitly unresolved package versions and metadata in `docs/compliance/licenses/LICENSE_BUNDLE_2026-12-19.json`."
        if bundle_manifest is not None
        else "- Companion collected licence/notice bundle has not been generated."
    )
    lines = [
        "# Third-party dependency licence inventory",
        "",
        "This file is a consolidated **metadata index** generated from the checked-in Node and Python licence inventories. "
        "It is not a legal notice bundle and does not replace the actual licence texts, copyright statements or NOTICE "
        "obligations of the packaged dependencies. Do not treat a licence expression, author or homepage in this table as "
        "a full attribution notice or legal advice.",
        "",
        f"- Node inventory ({node['generated_on']}): **{node['package_entries']} package entries / {sum(len(item['versions']) for item in node['packages'])} name-version pairs** across {len(node['license_expression_counts'])} licence expressions; source: `{node['source_command']}`.",
        f"- Python inventory ({python['generated_on']}): **{python['distribution_count']} installed distributions**; source: `{python['source']}`.",
        "- Scope limits: Node covers the full installed production+development graph. Python covers the current `.venv` (project/test tools) and not every optional-extra component in the all-groups SBOM.",
        bundle_summary,
        "- Limits: the text bundle collects locally installed root/packaged licence and notice files only. Some installed Node packages ship no root licence file (listed as unresolved), compound expressions still require legal review, optional Python extras are outside the current-environment inventory, and neither SBOM is signed or externally integrity-verified. This remains distribution evidence, not legal advice or a complete compliance certification.",
        "",
        "## Node dependency entries",
        "",
        "Grouped by pnpm-reported licence expression, then package name. `name@version` tokens are the identity to check in a future notice bundle.",
        "",
    ]
    grouped: dict[str, list[dict[str, object]]] = defaultdict(list)
    for item in node["packages"]:
        grouped[str(item["license"])].append(item)
    for license_name in sorted(grouped):
        entries = sorted(grouped[license_name], key=lambda item: str(item["name"]).lower())
        counts = sum(len(item["versions"]) for item in entries)
        lines.append(f"### {license_name} ({len(entries)} entries / {counts} name-version pairs)")
        lines += ["", "| Package | Version(s) | Licence | Author / homepage |", "|---|---|---|---|"]
        for item in entries:
            identities = ", ".join(f"{item['name']}@{version}" for version in item["versions"])
            attribution = " / ".join(str(value) for value in (item.get("author"), item.get("homepage")) if value)
            lines.append(f"| `{_cell(identities)}` | {_cell(', '.join(item['versions']))} | {_cell(item['license'])} | {_cell(attribution)} |")
        lines.append("")
    lines += [
        "## Python installed distributions",
        "",
        "Grouped by the `license_expression` reported by package metadata. These metadata strings are not normalized licence expressions and may omit bundled third-party notices.",
        "",
    ]
    grouped_py: dict[str, list[dict[str, object]]] = defaultdict(list)
    for item in python["distributions"]:
        grouped_py[str(item.get("license_expression") or item.get("license") or "UNKNOWN")].append(item)
    for license_name in sorted(grouped_py):
        entries = sorted(grouped_py[license_name], key=lambda item: str(item["name"]).lower())
        lines.append(f"### {license_name} ({len(entries)} distributions)")
        lines += ["", "| Distribution | Version | Reported licence |", "|---|---|---|"]
        for item in entries:
            lines.append(f"| `{_cell(item['name'])}` | {_cell(item['version'])} | {_cell(item.get('license_expression') or item.get('license'))} |")
        lines.append("")
    lines += [
        "## Required follow-up before distribution",
        "",
        "Resolve the explicitly listed missing Node licence-text entries with upstream source ownership, review dual-licensed expressions against the chosen use, cover any optional Python extras in release packaging, and produce signed release provenance verified on clean machines. This index and companion bundle do not claim those steps are complete or sufficient.",
        "",
    ]
    (root / args.output).write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {args.output}: Node {node['package_entries']} entries, Python {python['distribution_count']} distributions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

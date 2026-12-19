#!/usr/bin/env python3
"""Collect installed root-level licence/notice texts into a deterministic bundle.

This improves local release evidence; it is not a legal sufficiency review and
does not fetch or verify remote package integrity.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

PATTERN = re.compile(r"^(licen[cs]e|copying|notice)", re.IGNORECASE)


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _node_texts(root: Path, inventory: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    store = root / "apps/app/node_modules/.pnpm"
    entries: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    for item in sorted(inventory["packages"], key=lambda row: str(row["name"]).lower()):
        name = str(item["name"])
        for version in sorted(item["versions"]):
            enc = f"{name.replace('/', '+')}@{version}"
            directories = sorted(
                path for path in store.glob(enc + "*")
                if path.name == enc or path.name[len(enc):len(enc) + 1] in {"_", "("}
            )
            package_dir = next(
                (path / "node_modules" / name for path in directories if (path / "node_modules" / name).is_dir()),
                None,
            )
            files: list[dict[str, Any]] = []
            if package_dir is not None:
                for path in sorted(package_dir.iterdir()):
                    if path.is_file() and PATTERN.match(path.name):
                        raw = path.read_bytes()
                        files.append({
                            "path": path.name,
                            "bytes": len(raw),
                            "sha256": _sha(raw),
                            "text": raw.decode("utf-8", errors="replace"),
                        })
            if not files:
                missing.append({
                    "ecosystem": "npm", "name": name, "version": version,
                    "license": item.get("license"),
                    "reason": "installed package directory absent" if package_dir is None else "no root licence/notice file",
                })
                continue
            entries.append({
                "ecosystem": "npm", "name": name, "version": version,
                "license": item.get("license"), "files": files,
            })
    return entries, missing


def _metadata_headers(text: str) -> dict[str, str]:
    headers: dict[str, str] = {}
    for line in text.splitlines():
        if not line.strip():
            break
        if ": " in line and not line.startswith((" ", "\t")):
            key, value = line.split(": ", 1)
            headers[key] = value
    return headers


def _python_texts(root: Path, inventory: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    entries: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    site_candidates = sorted((root / ".venv/lib").glob("python*/site-packages"))
    site = site_candidates[-1] if site_candidates else None
    if site is None:
        return entries, [{"ecosystem": "pypi", "name": "*", "version": "*", "reason": "site-packages not found"}]
    by_dist: dict[tuple[str, str], Path] = {}
    for dist_info in sorted(site.glob("*.dist-info")):
        metadata = dist_info / "METADATA"
        if not metadata.is_file():
            continue
        headers = _metadata_headers(metadata.read_text(encoding="utf-8", errors="replace"))
        if headers.get("Name") and headers.get("Version"):
            by_dist[(headers["Name"].lower().replace("_", "-"), headers["Version"])] = dist_info
    for item in sorted(inventory["distributions"], key=lambda row: str(row["name"]).lower()):
        name = str(item["name"])
        if name.lower().replace("_", "-") == "copilot-rag-benchmark":
            continue
        version = str(item["version"])
        dist_info = by_dist.get((name.lower().replace("_", "-"), version))
        files: list[dict[str, Any]] = []
        if dist_info is not None:
            candidates = [path for path in sorted(dist_info.iterdir()) if path.is_file() and PATTERN.match(path.name)]
            licenses_dir = dist_info / "licenses"
            if licenses_dir.is_dir():
                candidates.extend(path for path in sorted(licenses_dir.rglob("*")) if path.is_file())
            for path in candidates:
                raw = path.read_bytes()
                files.append({
                    "path": path.relative_to(dist_info).as_posix(),
                    "bytes": len(raw),
                    "sha256": _sha(raw),
                    "text": raw.decode("utf-8", errors="replace"),
                })
        if not files:
            missing.append({
                "ecosystem": "pypi", "name": name, "version": version,
                "license": item.get("license_expression") or item.get("license"),
                "reason": "distribution metadata absent" if dist_info is None else "no packaged licence file",
            })
            continue
        entries.append({
            "ecosystem": "pypi", "name": name, "version": version,
            "license": item.get("license_expression") or item.get("license"), "files": files,
        })
    return entries, missing


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="THIRD_PARTY_LICENSES.txt")
    parser.add_argument("--manifest", default="docs/compliance/licenses/LICENSE_BUNDLE_2026-12-19.json")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    node_inventory = json.loads((root / "docs/compliance/licenses/node-licenses.json").read_text())
    python_inventory = json.loads((root / "docs/compliance/licenses/python-runtime.json").read_text())
    entries, missing = _node_texts(root, node_inventory)
    py_entries, py_missing = _python_texts(root, python_inventory)
    entries.extend(py_entries)
    missing.extend(py_missing)
    lines = [
        "COPILOT RAG BENCHMARK — THIRD-PARTY LICENCE AND NOTICE TEXT BUNDLE",
        "Generated from locally installed packages; not legal advice. This bundle collects root-level",
        "licence/notice files present in installed distributions. It does not resolve compound licence",
        "choices, bundled transitive notices, optional Python extras or verify package integrity.",
        f"npm entries: {len(entries) - len(py_entries)}; PyPI entries: {len(py_entries)}; unresolved entries: {len(missing)}",
        "",
    ]
    for entry in entries:
        lines += [
            "=" * 78,
            f"{entry['ecosystem']} package: {entry['name']}@{entry['version']}",
            f"Reported licence metadata: {entry.get('license')}",
        ]
        for file in entry["files"]:
            lines += [
                f"--- {file['path']} ({file['bytes']} bytes, sha256 {file['sha256']}) ---",
                file["text"].rstrip("\n"),
                "",
            ]
    lines += ["=" * 78, "UNRESOLVED PACKAGE LICENCE TEXT ENTRIES", ""]
    for item in missing:
        lines.append(f"- {item['ecosystem']} {item['name']}@{item['version']}: {item['reason']}")
    if not missing:
        lines.append("None in the inspected inventories.")
    text = "\n".join(lines) + "\n"
    manifest = {
        "schema": "licence-bundle-v1",
        "generated_from_local_installs": True,
        "scope_limits": [
            "root-level/packaged licence and notice files only; not legal review",
            "no external package integrity verification or signing",
            "Python coverage limited to the current virtual environment, not optional extras",
            "unresolved entries are listed explicitly in THIRD_PARTY_LICENSES.txt and below",
        ],
        "bundle_sha256": _sha(text.encode()),
        "bundle_bytes": len(text.encode()),
        "entries": [
            {
                "ecosystem": entry["ecosystem"], "name": entry["name"],
                "version": entry["version"], "license": entry.get("license"),
                "files": [
                    {"path": file["path"], "bytes": file["bytes"], "sha256": file["sha256"]}
                    for file in entry["files"]
                ],
            }
            for entry in entries
        ],
        "missing": missing,
        "counts": {"entries": len(entries), "missing": len(missing)},
    }
    (root / args.output).write_text(text, encoding="utf-8")
    manifest_path = root / args.manifest
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote {args.output}: {len(entries)} packages, {sum(len(e['files']) for e in entries)} files, {len(missing)} unresolved")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Record hashes of the local build inputs and outputs (not a signed attestation)."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
from datetime import UTC, datetime
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def command_text(*command: str) -> str:
    try:
        completed = subprocess.run(command, capture_output=True, text=True, check=False, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return "unavailable"
    text = (completed.stdout or completed.stderr).strip().splitlines()
    return text[0].strip() if text else "unavailable"


def file_record(root: Path, relative: str, *, build_output: bool = False) -> dict[str, object]:
    path = root / relative
    return {
        "path": relative.replace("\\", "/"),
        "kind": "build_output" if build_output else "input",
        "bytes": path.stat().st_size,
        "sha256": sha256(path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        default="docs/audit/BUILD_PROVENANCE_2026-12-19.json",
        help="JSON report path relative to the repository root.",
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    records: list[dict[str, object]] = []
    for relative in (
        "pyproject.toml",
        "uv.lock",
        "apps/app/package.json",
        "apps/app/tsconfig.json",
        "apps/app/vite.config.ts",
        "apps/app/pnpm-lock.yaml",
        "apps/desktop/src-tauri/Cargo.toml",
        "apps/desktop/src-tauri/Cargo.lock",
        "LICENSE",
    ):
        if (root / relative).exists():
            records.append(file_record(root, relative))
    outputs: list[dict[str, object]] = []
    for relative in (
        "dist/copilot_rag_benchmark-0.1.0-py3-none-any.whl",
        "dist/copilot_rag_benchmark-0.1.0.tar.gz",
    ):
        if (root / relative).exists():
            outputs.append(file_record(root, relative, build_output=True))
    ui_dist = root / "apps/app/dist"
    if ui_dist.exists():
        for path in sorted(ui_dist.rglob("*")):
            if path.is_file():
                outputs.append(file_record(root, path.relative_to(root).as_posix(), build_output=True))
    payload = {
        "schema": "copilot-rag-benchmark-local-build-provenance-v1",
        "recorded_at_utc": datetime.now(UTC).isoformat(),
        "project": {"name": "copilot-rag-benchmark", "version": "0.1.0"},
        "release_status": {
            "kind": "local-unpublished-unsigned-build",
            "published": False,
            "signed": False,
            "attestation": "none: hashes alone are not an authenticated build provenance claim",
        },
        "source_revision": {
            "git_head": command_text("git", "rev-parse", "HEAD"),
            "git_tree": command_text("git", "rev-parse", "HEAD^{tree}"),
            "note": (
                "Revision observed at record time. The Python/UI artifacts were built from the clean HEAD "
                "before this provenance/documentation change; docs and scripts added after the build are not "
                "inside those artifacts."
            ),
        },
        "build_commands": ["uv build", "pnpm --dir apps/app build"],
        "toolchain": {
            "host_python": platform.python_version(),
            "project_python": command_text("uv", "run", "python", "--version"),
            "node": command_text("node", "--version"),
            "pnpm": command_text("pnpm", "--version"),
            "uv": command_text("uv", "--version"),
            "rustc": command_text("rustc", "--version"),
            "cargo": command_text("cargo", "--version"),
            "os": platform.system(),
            "architecture": platform.machine(),
        },
        "inputs": records,
        "build_outputs": outputs,
        "limitations": [
            "This is a local point-in-time hash record, not a signed attestation or SLSA provenance.",
            "No installer/updater, clean-machine verification, package publication or signing is claimed.",
            "Artifact hashes are not a reproducibility claim; rebuilds may differ in metadata/order/timestamps.",
            "Dependency licence texts and full third-party NOTICE packaging remain separate open work.",
        ],
    }
    destination = root / args.output
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {args.output}: {len(records)} inputs, {len(outputs)} build outputs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# Local build provenance snapshot — 2026-12-19

This is an **unsigned, local point-in-time hash record**, not a published release or an authenticated build attestation. The machine-readable record is [BUILD_PROVENANCE_2026-12-19.json](BUILD_PROVENANCE_2026-12-19.json), produced by `python3 scripts/generate_build_provenance.py`.

## Observed build inputs

| Item | Observed value |
|---|---|
| Project | `copilot-rag-benchmark` 0.1.0 |
| Git source revision | `e877ffcd237ae94e150b94f389a37da88385016a` |
| Git source tree | `36534c9a57a60801c806f99953f4aa7cbaa2e24f` |
| Build commands | `uv build`; `pnpm --dir apps/app build` |
| Project Python | Python 3.11.15 via `uv run python --version` |
| Host Python | 3.13.7 (used only to run the provenance script) |
| Node / pnpm / uv | v22.23.2 / 12.29.0 / uv 0.9.28 |
| Rust toolchain | rustc 1.98.0 / cargo 1.98.0 |
| Platform | Darwin arm64 (macOS) |

The JSON records SHA-256 and byte count for nine checked build inputs: `pyproject.toml`, `uv.lock`, `apps/app/package.json`, `apps/app/tsconfig.json`, `apps/app/vite.config.ts`, `apps/app/pnpm-lock.yaml`, `apps/desktop/src-tauri/Cargo.toml`, `apps/desktop/src-tauri/Cargo.lock` and `LICENSE`. It also hashes **21 build outputs**: the local Python wheel and source distribution plus all 19 files under `apps/app/dist` (the entry/index and every emitted asset).

Key outputs from that snapshot:

- Wheel: `dist/copilot_rag_benchmark-0.1.0-py3-none-any.whl` — SHA-256 `aaa67dad2ab0020bb41c59b02c624f706be2374701ffc2fa7a237678f9050dcb` (231,607 bytes).
- Source distribution: `dist/copilot_rag_benchmark-0.1.0.tar.gz` — SHA-256 `51292ce143df6edfcc2f7792a8e5a19ff15081c23b3dc5f8ec2e7604144f078a` (2,502,814 bytes).
- The full asset-by-asset list is only in the JSON; do not copy a prefix from this prose as a verification value.

## Reproduction and use

1. Check out the recorded source revision with clean working tree and install from the lockfiles.
2. Run `uv build` and `pnpm --dir apps/app build` from the repository root.
3. Run `python3 scripts/generate_build_provenance.py` and compare input hashes; compare output hashes before/after using the full SHA-256 values.
4. Treat any mismatch as a different build: do not overwrite this snapshot to make a check pass. Record a new dated snapshot instead.

## Limits and non-claims

- This is not a signed attestation, SLSA statement, transparency-log entry, notarized installer or release approval. Hashes can be recomputed by anyone and do not prove who built the artifact.
- The artifacts were built locally from the clean recorded source state. Documentation and script changes added after that build are not inside those artifacts.
- Rebuild bytes are not guaranteed to be reproducible across timestamps, dependency layouts or platforms; matching hashes are evidence of identical bytes, not proof of clean or reproducible construction.
- No installer, updater, published package, clean-machine test or Windows/Linux runtime evidence is provided here. See the SBOM/licence inventories for their separate, also incomplete, coverage and obligations. Third-party notice texts and full transitive NOTICE packaging remain open work.

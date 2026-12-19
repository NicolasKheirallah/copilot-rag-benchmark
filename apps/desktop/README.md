# Desktop shell (Tauri 2 scaffold)

This directory contains a minimal Tauri 2 Rust shell that opens an existing authenticated local-engine UI in a native webview. It is a scaffold for future desktop packaging, **not a packaged desktop product**:

- the Tauri shell itself does not bundle or launch the Python engine; a separate development launcher can start it as a sibling process;
- it does not create/manage a workspace;
- it is not a signed/notarized installer and has no updater;
- its build status is measured in [docs/QUALITY_SCORECARD.md](../../docs/QUALITY_SCORECARD.md) and is not a default gate claim.

The verified desktop-class path today is the browser app served by the Python engine
(`uv run copilot-rag-benchmark serve --ui-dir apps/app/dist`).

## Run the shell against a local engine

```bash
uv sync --extra dev
pnpm --dir apps/app install
pnpm --dir apps/app build

# Terminal A: start a local engine and copy its printed **Local URL**
uv run copilot-rag-benchmark init --demo
uv run copilot-rag-benchmark serve --ui-dir apps/app/dist --port 8792 --no-open

# Terminal B: pass the launch URL only as an ephemeral environment value
export COPILOT_RAG_BENCHMARK_ENGINE_URL='http://127.0.0.1:8792/?token=<the-token-from-terminal-A>'
cargo run --manifest-path apps/desktop/src-tauri/Cargo.toml
```

The shell accepts only an `http` URL whose host is `127.0.0.1`, `localhost`, or `[::1]`. It opens the URL in a webview window at 1440×1000 (minimum 1024×720). This means the same local API authorization, CSP, Host/Origin checks, and UI behavior apply as in a browser. The URL contains the per-process bearer token; it is read from the environment at launch (not written to disk by this scaffold, not printed by the Rust code). Do not commit it. In this manual path, closing the window does not stop the separately started Python engine.

## One-command development launcher (not packaging)

After the same `uv sync --extra dev` and UI build steps, run:

```bash
uv run python scripts/desktop_launcher.py --workspace .copilot-rag-benchmark
```

The launcher starts the local Python engine in the current environment (`python -u -m copilot_rag_benchmark ... serve --no-open`), waits up to `--timeout` seconds for its `Local URL:` line, validates that it is http on a loopback host with no embedded username/password, and starts the Tauri shell with the URL in the child process environment only. It never prints the URL or bearer token, and it does not forward engine stdout. On shell exit, Ctrl+C, startup timeout or failure it terminates the engine, escalating to kill after five seconds. On POSIX it starts children in separate sessions and stops their process groups too, so a cargo-run desktop binary or other descendant is cleaned up; Windows uses the direct-child terminate/kill path. Without `--workspace`, the CLI default workspace is used. `--shell-command` (place it last) can replace the default `cargo run` command with another shell invocation.

This is development orchestration, not a sidecar distributable: it still needs the source checkout, Python environment, Cargo/Rust and a built UI. It has no bundled runtime, installer, signing, updater or clean-VM claim.

## Files

- `src-tauri/Cargo.toml`, `build.rs`, `tauri.conf.json` — Tauri 2 project/config.
- `src-tauri/src/main.rs`, `src-tauri/src/lib.rs` — launch URL validation and native window creation.
- `src-tauri/capabilities/default.json` — minimal core capability for the `main` window.
- `ui/index.html` — fallback build asset; the runtime window loads the authenticated local-engine URL, not this page.
- [`scripts/desktop_launcher.py`](../../scripts/desktop_launcher.py) — development-only engine/shell launcher with ephemeral URL handoff and shutdown cleanup.

## Why this is not yet a release

A distributable desktop app still needs a bundled runtime strategy (Python plus optional MCP/embeddings/keyring packages), packaging of a verified sidecar, installer/code-signing/notarization, update policy, and clean-VM verification on each OS. The development launcher proves a local start/token-handoff/stop loop only; it does not bundle those tools or narrow the shipping boundary. Those are Phase 5 roadmap items.

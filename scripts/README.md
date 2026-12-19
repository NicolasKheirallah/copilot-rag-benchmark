# Scripts

Developer entry points for checks, generation and local feasibility work. They are not imported by the installed package unless a command names them.

| Script | Purpose |
|---|---|
| `verify-cli-demo.mjs` | Clean-workspace CLI smoke: initialize, validate, run, resume refusal, compare, report and export |
| `verify-ui.mjs` | UI unit tests, typecheck and production build |
| `verify-e2e.mjs` | Playwright flows and accessibility smoke against a fresh local engine |
| `verify-security.mjs` | Security and boundary tests |
| `verify-lint.mjs` | Ruff over source, tests and scripts |
| `verify-desktop.mjs` | Tauri scaffold formatting, clippy, check, Rust test and launcher tests |
| `verify-cli-demo.mjs` | end-to-end local CLI workflow |
| `audit-dependencies.mjs` | Online OSV and pnpm advisory audit |
| `generate_openapi.py` | Regenerate `docs/api/openapi.json` from the API route declarations |
| `generate_licence_bundles.py`, `generate_node_sbom.py`, `generate_third_party_notices.py` | Maintain the checked-in licence notices, inventories and SBOMs under `docs/compliance/` |
| `desktop_launcher.py` | Start the local engine and Tauri shell as sibling processes for development |
| `performance_probe.py`, `sqlite_soak_probe.py`, `sqlite_contention_probe.py` | Machine-local probes; not CI thresholds or SLAs |
| `coverage_guided_fuzz.py`, `fuzz_output_parsers.py`, `mutation_probe.py` | Exploratory robustness checks |

Other `verify-*.mjs` scripts cover individual subsystems and run the matching tests. Use `node <script>` from the repository root. CI also runs the main Python, UI, desktop and advisory checks directly.

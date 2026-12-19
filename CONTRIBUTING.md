# Contributing

Thanks for helping improve Copilot RAG Benchmark. This project is an early alpha; correctness of evidence matters more than breadth of claims.

## Ground rules

- Be respectful; follow the [Code of Conduct](CODE_OF_CONDUCT.md).
- Every metric or comparison change needs a worked example or an explicit regression test. If a convention changes, update the documentation and metric definitions in the same change.
- Never make a benchmark claim from fixture or synthetic data without those labels. Never present a provider's native score as comparable across providers.
- Do not add live Microsoft calls, secret logging, telemetry, or unreviewed content upload paths.
- Keep provider-specific behavior inside adapters. The runner owns timing, retries, checkpoints, evaluation, and cost aggregation.
- Reports must remain script-free/self-contained; raw payloads stay local by default.

## Development setup

See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md). In short:

```bash
uv sync --extra dev
uv run pytest -q
pnpm --dir apps/app install
pnpm --dir apps/app test
pnpm --dir apps/app build
pnpm --dir apps/app exec playwright test
```

Use `pnpm --dir apps/app exec playwright install chromium` once if no Chromium is present.

## Pull requests

1. Open or reference an issue describing the problem/evidence gap.
2. Keep changes scoped. Split refactors from behavior changes where practical.
3. Add/adjust tests and user-facing docs. Update the quality scorecard only with measured evidence; do not copy aspirational numbers.
4. Run the affected checks and include commands/results in the PR description.
5. Describe limitations and unverified paths explicitly. A PR with no live credentials cannot claim live verification.

CI definitions live in `.github/workflows/ci.yml`; they may not have run on every platform yet. Local verification notes should state the OS/Python/Node actually used.

## Changing the evaluation contract

Read [EVALUATION_METHODOLOGY.md](EVALUATION_METHODOLOGY.md) and `src/copilot_rag_benchmark/metrics.py` first. Metric keys include `@K`. Preserve the distinction between `null` (undefined) and zero. If you change dedup, unjudged handling, failure exclusion, or nDCG, update:

- `metrics.py` docs/definitions and tests with an independently computed example;
- `docs/research/EVALUATION_METHODOLOGY.md` or a dated addendum and this root summary;
- report definitions/UI labels and any scorecard evidence.

Do not add a configuration option that lets unjudged documents count as relevant. That option is intentionally rejected.

## Adding a provider

1. Implement `Provider` in `providers/`, returning a validated `RetrievalResponse` with canonical hits, ranking policy, score semantics, result unit, cost/usage observations, and diagnostics.
2. Declare accurate `ProviderCapabilities` (top-K limit, filter support, permission trimming, maturity, live_verified=false until live evidence exists).
3. Validate provider/query identifiers; fail closed on unsupported filters and request limits via typed errors. Retryable errors should be typed and bounded by the runner.
4. For a built-in provider, register the definition/factory in `providers/registry.py`. For an external/custom adapter, call the public `providers.register_provider` API with definition, capabilities and factory, then load the module through `COPILOT_RAG_PROVIDER_PLUGINS`; see [docs/PROVIDER_PLUGINS.md](docs/PROVIDER_PLUGINS.md).
5. Add raw-shape fixture tests with an injected transport and no real network calls. Cover malformed responses, auth/rate-limit mapping, and ordering policy.
6. Update docs' capability matrix and UI-facing copy; never claim live verification without dated, reviewed evidence.

Secrets belong in env/keychain only. Provider config is exported (fixture path reduced to basename), so never add secret-bearing settings.

### External provider plugins

Plugin modules are trusted in-process code, not sandboxed extensions. Enable them explicitly with `COPILOT_RAG_PROVIDER_PLUGINS=package.module` (comma-separate multiple modules); no workspace scanning or package installation occurs. The contract is `register_provider(key, definition=..., capabilities=..., factory=...)`; API and CLI config builders use the declared `default_execution_mode`, registering built-in keys or wrong capability/provider identities fails closed, and plugin definitions never claim live verification. The working example is [examples/provider_plugins/echo_provider.py](examples/provider_plugins/echo_provider.py), and [docs/PROVIDER_PLUGINS.md](docs/PROVIDER_PLUGINS.md) documents trust, settings/secrets and the no-sandbox/no-auto-discovery boundary. Gate G18 covers registration, factory failure, env loading, a real local run and API/CLI default-mode handling.

## Adding datasets

- Import a supported format via the CLI/API or submit a generator with deterministic tests.
- Include provenance, license, languages, and qrels rationale. Label synthetic data `synthetic: true`.
- Validate ACL/qrel consistency. Unjudged documents are non-relevant; warnings for no positive qrels are expected.
- Use the validation report and note any BEIR/CSV/Parquet metadata limitations.
- Do not commit private tenant content, personal data, or credentials. Use sanitized fixtures.

## Security issues

Do not open a public issue for a vulnerability involving credentials, data exposure, or auth bypass. Follow [SECURITY.md](SECURITY.md).

## License

By contributing you agree your contribution is licensed under the [MIT License](LICENSE), and that you have the right to submit it.

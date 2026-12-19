# Provider plugins

Status: implemented external extension contract, verified by gate G18 on 2026-12-19. This is the path for evaluating a custom RAG system without editing the built-in registry.

## Trust boundary

Provider plugins are **trusted in-process Python code**. Importing a plugin executes arbitrary code with the same filesystem, network and credential access as the engine. Only set `COPILOT_RAG_PROVIDER_PLUGINS` to modules you control and have reviewed. The engine does not discover plugins from the workspace, does not install packages, and does not sandbox or sign them. `live_verified` is always false for plugin definitions; the gate checks structure, not the honesty of your capability claims or the quality of your retrieval system.

### Optional source pinning (integrity check, not a sandbox)

For reviewed module files, set `COPILOT_RAG_PROVIDER_PLUGIN_SHA256` to a comma-separated allowlist of `module.name=<64 lowercase hex sha256>` entries matching the module files requested through `COPILOT_RAG_PROVIDER_PLUGINS`. Generate a digest from the exact source file you reviewed (for example `shasum -a 256 path/to/plugin.py`). When this variable is set, loading fails closed **before importing** on a missing pin for any requested module, a pin for an unrequested module, malformed/duplicate pins, unreadable/namespace/extension modules, or any SHA-256 mismatch. Module names must be valid dotted Python identifiers. Providers list/definition output exposes `plugin_integrity` (`sha256-pinned` or `unpinned-trusted`), `plugin_source_sha256`, `plugin_module` and `plugin_source_path` so consumers can distinguish reviewed pins from plain trusted loading.

Pinning detects changes to the source file at load time; it does **not** sandbox the plugin, restrict imports/filesystem/network/credentials, verify bytecode caches or protect against a source file changing after the check (TOCTOU). A matching pin is not a signature or proof of safety. Continue to run only reviewed code in an appropriately isolated environment.

### Optional subprocess isolation and macOS sandbox

Set `COPILOT_RAG_PLUGIN_ISOLATION=1` to run plugin factory construction and query execution in a line-delimited-JSON child process. On macOS, also set `COPILOT_RAG_PLUGIN_OS_SANDBOX=1` to launch that worker under `sandbox-exec` with denies for filesystem writes and network access (process execution, reads, sysctl/mach lookups and /dev/null writes remain allowed). This is optional, macOS-only OS confinement; other platforms have process isolation only.

**Remaining boundary (important):** the parent must still import the plugin module and run its top-level `register_provider` call to discover its factory and capabilities. Top-level module code therefore executes trusted and unconfined in the parent; only factory construction and subsequent query execution are placed in the child/sandbox. Do not put untrusted side effects at import time. Worker requests are serialized; the per-query wall-clock allowance starts after acquiring that request lock, so waiting behind another local request is not counted. A timeout terminates the worker so stale replies cannot poison later calls. Optional source pinning is integrity checking, not isolation.

## Enable a plugin

Set a comma-separated list of importable module names before invoking the CLI or API server:

```bash
PYTHONPATH=. COPILOT_RAG_PROVIDER_PLUGINS=examples.provider_plugins.echo_provider \
  uv run copilot-rag-benchmark providers show example-echo --json
```

The working example is [examples/provider_plugins/echo_provider.py](../examples/provider_plugins/echo_provider.py). It is a test-only first-document echo, not a quality-bearing retriever; copy its shape for a real package. Modules are imported on first registry use and cached for the process; restart the process to reload code. Environment module loading is explicit—there is no setuptools-entry-point auto-discovery. Programmatic callers that create a provider before any registry lookup can call `load_provider_plugins()` first.

## Registration contract

A module calls the public `register_provider` while being imported:

```python
from copilot_rag_benchmark.providers import register_provider

register_provider(
    "my-adapter",                    # lowercase key matching [a-z0-9][a-z0-9._-]{0,79}
    definition={
        "name": "My adapter",
        "short_description": "What it retrieves",
        "default_settings": {},
        "execution_modes": ["local"],  # local, live and/or fixture
        "default_execution_mode": "local",
        "requires": "What credentials/index state are needed",
        "cost_summary": "How billing works",
        "limits": ["Known constraints"],
        "docs_url": "",
        "family": "custom-rag",        # custom-rag or microsoft-365
    },
    capabilities=my_capabilities,       # (provider_id, execution_mode) -> ProviderCapabilities
    factory=my_factory,                 # keyword args: config, bundle, workspace, transport
)
```

- `capabilities` must return `ProviderCapabilities` whose `provider_id` is the supplied `provider_id`; the function is called with the key and default mode during registration.
- `factory` receives `ProviderConfig`, the loaded dataset `DatasetBundle`, `Workspace` and an optional injectable `HttpTransport`. It must return a `Provider` whose `config` equals the requested config and whose `capabilities.provider_id` equals `config.id`. The base `Provider.query` checks query/provider ids and applies filter/limit validation; `execute` returns a validated `RetrievalResponse`.
- `default_settings` are merged by the builder. Use `execution_mode` to select another allowed mode. API and CLI config builders default to `default_execution_mode`; local mode receives the local corpus binding and `indexing_status=complete`, so only declare local if retrieval uses the benchmark bundle rather than a stale external index.
- Built-in keys cannot be replaced. Re-registering a key in the same process is an error. A plugin that returns the wrong object, a provider with a different config, or mismatched capability/provider ids fails closed with `ConfigError`.
- Secrets belong in environment/keychain resolution inside `execute`, never in exported `settings`. Reports export provider configuration, including plugin settings.
- Adapter authors remain responsible for accurate capability claims, safe request handling, retryable error mapping, timeout/limit behavior and tests with fixture transports. The runner owns timing, retry bounds, checkpoints, metrics and evaluation.

## Testing and boundary

Gate G18 runs [tests/test_provider_plugins.py](../tests/test_provider_plugins.py): public registration and listing, default/local mode in API and CLI config builders, a completed plugin run through `run_benchmark`, env-module loading through the real CLI, conflict/metadata/capability/factory rejection, and a bad-module error path. The error path checks that `providers list --json` with a missing env module returns the structured `CONFIG_ERROR` envelope (exit 2, no traceback). It also invokes the example adapter with the env var and asserts its unverified metadata.

Not provided: a plugin installation or management UI, browser-level plugin flow, package discovery, dependency management, cross-platform OS sandboxing or top-level-import confinement, signatures, unregister/reload API, version compatibility negotiation, or automatic live validation. Plugins appear in the generic provider-definition API and CLI; consumers must treat metadata as author-declared claims. The scorecard's limitations section records this boundary.

## Built-in Azure AI Search adapter (not a plugin)

`azure-ai-search` is a built-in REST adapter for an existing Azure AI Search index. Configure `endpoint=https://<service>.search.windows.net`, `index_name`, optional `api_version` (default `2023-11-01`), `query_type` (`simple`, `full`, or `semantic`), and explicit document field names (`id_field`, `title_field`, `content_field`, `url_field`, default `id`/`title`/`content`/`url`). The query key is read only from the environment variable named by `api_key_env` (default `COPILOT_RAG_AZURE_SEARCH_KEY`); it is never stored in settings or emitted in responses/errors. Do not place keys in exported provider settings.

The adapter sends `POST /indexes/{index_name}/docs/search?api-version=...` with `{search, top, queryType, count:false}` and an `api-key` header. It accepts only a plain HTTPS `*.search.windows.net` origin, rejects credentials, paths, queries and fragments, and uses the shared timeout/body-cap/cancellation transport. Returned `value` order is preserved; `@search.score` is retained only when finite and marked provider-defined (never cross-provider comparable). Missing/non-string mapped IDs or non-array `value` values fail typed. HTTP error classes and `Retry-After` use the shared mapping.

It does **not** implement metadata-filter mapping or pagination: a query carrying canonical filters fails closed with `UNSUPPORTED_FILTERS`. Semantic top is capped at 50 and simple/full top at 1000. `fixture` mode reads recorded `{"responses": {query_id: raw_provider_object}}` and requires no key or network. Tests use an injected transport only; no live Azure service, index configuration, auth policy, cost or retrieval quality has been verified. Pricing is deliberately left unknown.

## Built-in custom REST / OpenAI-compatible adapter (not a plugin)

`custom-rest` covers declarative JSON retrieval services without loading Python. Configure `endpoint`, `request_preset` (`generic` or `openai-compatible`), `method` (`POST` default; `GET` for generic only) and mapping:

- generic POST body uses `query_field`/`top_field` (defaults `query`/`top_k`); generic GET uses URL-encoded `query_param`/`top_param` (`q`/`top_k`);
- `openai-compatible` POST sends `{"model": settings.model, "input": query.text, "top_k": limit}`;
- `items_path` is a dot-separated path to the result array (`results` default); `id_field`, `title_field`, `text_field`, `url_field`, `score_field` map each item (blank optional fields allowed except required `id_field`).

Supply an optional credential through the environment variable named `auth_env` (default `COPILOT_RAG_REST_API_KEY`) in `auth_header` (`Authorization`) with `auth_scheme` (`Bearer`; empty sends raw). Empty `auth_env` disables auth. Credentials are never stored in settings or returned. Live endpoints require plain `https://` with no userinfo/fragment; localhost/internal hostnames and loopback/private/link-local/reserved literal addresses are rejected, and hostname resolution must yield public addresses only. DNS can change after validation, so egress controls are still recommended. Fixture mode may omit endpoint/auth and only validates mapping.

Returned order is preserved; optional finite score values are provider-defined and not cross-provider comparable. Malformed mapped items/ids fail typed; HTTP/Retry-After, response cap, timeout and cancellation use the shared transport. Metadata filters and pagination are not mapped and fail closed. No live custom service was exercised; tests use fixtures and injected transports. For trusted in-process Python retrieval or non-JSON protocols, use the plugin contract above.

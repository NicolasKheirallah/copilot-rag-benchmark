import { assert, finish, repoRoot, run } from "./lib/verify.mjs";

try {
  run(
    "External trusted provider-plugin registration: metadata, capabilities, factory validation, run execution, env-module loading and API/CLI default-mode handling",
    "uv",
    ["run", "pytest", "-q", "tests/test_provider_plugins.py", "tests/test_providers.py"],
  );
  const shown = run(
    "Explicit COPILOT_RAG_PROVIDER_PLUGINS loading of the working example adapter through the real CLI",
    "uv",
    ["run", "copilot-rag-benchmark", "providers", "show", "example-echo", "--json"],
    {
      capture: true,
      env: {
        PYTHONPATH: repoRoot,
        COPILOT_RAG_PROVIDER_PLUGINS: "examples.provider_plugins.echo_provider",
      },
    },
  );
  const payload = JSON.parse(shown.stdout);
  assert(payload.ok === true, "example plugin show response must be ok");
  assert(payload.provider.key === "example-echo", "example plugin key must be listed");
  assert(payload.provider.default_execution_mode === "local", "example plugin default mode must be local");
  assert(payload.provider.live_verified === false, "example plugin must not claim live verification");
  assert(payload.provider.runnable_now === true, "example plugin must be explicitly runnable");
  finish("provider plugin verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

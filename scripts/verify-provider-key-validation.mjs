import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "Malformed provider-key selections are rejected as ConfigError/HTTP 400 in real API preflight and CLI config-file paths (no unhashable TypeError/500), alongside the API and CLI suites",
    "uv",
    ["run", "pytest", "-q", "tests/test_api.py", "tests/test_cli.py"],
  );
  finish("provider key request validation passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

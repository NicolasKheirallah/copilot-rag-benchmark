import { finish, run } from "./lib/verify.mjs";

try {
  run("Python unit, scientific-validation, integration and CLI tests", "uv", [
    "run",
    "pytest",
    "-q",
    "--cov=copilot_rag_benchmark",
    "--cov-report=term",
    "--cov-fail-under=87.5",
  ]);
  finish("python verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

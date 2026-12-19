import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "LLM judge persistence: immutable records, metadata/detail, cascade, authenticated list/detail review API and CLI storage",
    "uv",
    [
      "run",
      "pytest",
      "-q",
      "tests/test_judge_persistence.py",
      "tests/test_llm_judge.py",
      "tests/test_api.py::test_judge_evaluation_read_api_is_authenticated_and_returns_summary_then_detail",
    ],
  );
  run(
    "Evaluation Lab stored uncalibrated judge-estimate panel, read-only and per-query detail",
    "pnpm",
    ["--dir", "apps/app", "exec", "vitest", "run", "src/pages/EvaluationLab.test.tsx"],
  );
  finish("judge persistence verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

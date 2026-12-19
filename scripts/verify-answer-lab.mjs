import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "Persisted answer evaluations, CLI auto-save and authenticated answer-evaluation API",
    "uv",
    ["run", "pytest", "-q", "tests/test_answer_evaluation.py", "tests/test_api.py", "-k", "answer_evaluation"],
  );
  run(
    "Evaluation Lab import/result/reopen/validation and cached-provider regression tests",
    "pnpm",
    ["--dir", "apps/app", "exec", "vitest", "run", "src/pages/EvaluationLab.test.tsx"],
  );
  finish("answer lab verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

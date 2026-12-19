import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "Extractive answer baseline API: authenticated stateless generation, option validation, artifact document and evaluation handoff",
    "uv",
    [
      "run",
      "pytest",
      "-q",
      "tests/test_extractive_answers.py",
      "tests/test_api.py::test_extractive_answer_generation_api_is_authenticated_stateless_and_evaluable",
    ],
  );
  run(
    "Evaluation Lab extractive baseline workflow: generate, load the artifact, evaluate and clear on provider change",
    "pnpm",
    ["--dir", "apps/app", "exec", "vitest", "run", "src/pages/EvaluationLab.test.tsx"],
  );
  finish("extractive API UI integration verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

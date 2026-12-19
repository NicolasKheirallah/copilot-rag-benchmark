import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "Deterministic extractive answer baseline: sentence selection, quoted citations, provenance, partial coverage, CLI artifact and evaluate handoff",
    "uv",
    ["run", "pytest", "-q", "tests/test_extractive_answers.py", "tests/test_answer_evaluation.py"],
  );
  finish("extractive answer baseline verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

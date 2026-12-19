import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "Deterministic grounded-answer artifact worked examples, contract rejection, partial coverage and CLI workflow",
    "uv",
    ["run", "pytest", "-q", "tests/test_answer_evaluation.py"],
  );
  finish("answer evaluation verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

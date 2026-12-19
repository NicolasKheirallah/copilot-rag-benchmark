import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "LLM answer-generation API: authentication, required consent, strict config validation, fixed server key, stateless 27-query fake-transport response, evaluator handoff and structured upstream errors",
    "uv",
    ["run", "pytest", "-q", "tests/test_api.py", "-k", "llm_answer_generation_api"],
  );
  finish("llm answer generation API verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

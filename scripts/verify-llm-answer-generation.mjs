import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "Experimental LLM answer generation: consent/key gating, fixed JSON prompt boundary, evidence budget, strict answer/citation validation, run coverage and CLI document/report output",
    "uv",
    ["run", "pytest", "-q", "tests/test_llm_answer_generation.py"],
  );
  finish("llm answer generation verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

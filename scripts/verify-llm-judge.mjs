import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "Experimental LLM judge: endpoint safety, explicit consent, strict response parsing, repeats, agreement, context budgets, coverage and CLI",
    "uv",
    ["run", "pytest", "-q", "tests/test_llm_judge.py"],
  );
  finish("llm judge verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "LLM-judge evaluation creation API: authentication, explicit consent, strict config, fixed server key only, 27-answer two-repeat fake-transport evaluation, persisted list/detail and no partial/no invalid-input transport",
    "uv",
    ["run", "pytest", "-q", "tests/test_api.py", "-k", "judge_evaluation_api_is_consented"],
  );
  finish("llm judge API verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

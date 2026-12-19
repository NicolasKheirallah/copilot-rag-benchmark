import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "Evaluation Lab LLM answer-generation panel: explicit consent, endpoint/model request shape, loaded document/source switch, multi-citation preview, download, evaluate handoff, provider-change clearing and API-error feedback",
    "pnpm",
    ["--dir", "apps/app", "exec", "vitest", "run", "src/pages/EvaluationLab.test.tsx"],
  );
  finish("llm answer generation UI verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

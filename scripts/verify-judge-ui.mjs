import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "Evaluation Lab LLM-judge creation form: loaded-answer requirement, endpoint/model/repeats, required consent, full-coverage gate, 201-loaded stored result selection and error-safe disabled states",
    "pnpm",
    ["--dir", "apps/app", "exec", "vitest", "run", "src/pages/EvaluationLab.test.tsx"],
  );
  finish("judge creation UI verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

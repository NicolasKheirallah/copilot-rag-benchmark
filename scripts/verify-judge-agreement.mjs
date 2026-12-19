import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "Chance-corrected judge claim-verdict repeat agreement: Fleiss kappa known examples, undefined designs, repeated-judgment result and summary counts",
    "uv",
    ["run", "pytest", "-q", "tests/test_llm_judge.py"],
  );
  run(
    "Evaluation Lab stored-estimate panel shows raw modal agreement plus chance-corrected claim-verdict Fleiss kappa without claiming human calibration",
    "pnpm",
    ["--dir", "apps/app", "exec", "vitest", "run", "src/pages/EvaluationLab.test.tsx"],
  );
  finish("judge agreement verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

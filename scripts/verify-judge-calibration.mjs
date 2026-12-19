import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "Human-review calibration worksheet: blind template provenance, recorded-evidence reconstruction, filled-label scoring (Cohen kappa + quadratic-weighted relevance kappa), coverage and mismatch rejection",
    "uv",
    ["run", "pytest", "-q", "tests/test_judge_calibration.py"],
  );
  finish("judge calibration workflow verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

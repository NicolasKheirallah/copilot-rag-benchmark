import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "Multiple-annotator calibration agreement: three labelled worksheets, pairwise n/raw/exact/within-one, defined-only kappa means, missing labels, unique-id and too-few-annotator rejection, no persistence",
    "uv",
    [
      "run",
      "pytest",
      "-q",
      "tests/test_judge_calibration.py::test_calibration_agreement_reports_pairwise_human_agreement_and_missingness",
    ],
  );
  finish("annotator agreement verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

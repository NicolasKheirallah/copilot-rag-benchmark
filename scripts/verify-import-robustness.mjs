import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "Malformed JSON, combined JSONL, BEIR, CSV and Parquet imports fail through DatasetValidationError with no raw parser exceptions, missing/nonfinite qrel grades are rejected, and valid round-trips still pass",
    "uv",
    ["run", "pytest", "-q", "tests/test_import_robustness.py", "tests/test_datasets.py"],
  );
  finish("import robustness verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

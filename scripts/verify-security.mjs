import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "Secret-handling, report-safety, adversarial-input, adapter and API boundary tests",
    "uv",
    [
      "run",
      "pytest",
      "-q",
      "tests/test_security.py",
      "tests/test_filters.py",
      "tests/test_reports.py",
      "tests/test_api.py",
      "tests/test_providers.py",
      "tests/test_microsoft_adapters.py",
      "tests/test_review_security.py",
    ],
  );
  finish("security verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

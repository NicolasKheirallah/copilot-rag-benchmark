import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "Regression gate: direction-aware thresholds, withheld-comparison handling, API parameters and CLI exit codes",
    "uv",
    [
      "run",
      "pytest",
      "-q",
      "tests/test_regression_gate.py",
      "tests/test_api.py::test_completed_run_reads_query_detail_compare_and_reports",
      "tests/test_cli.py::test_full_run_show_compare_report_and_control_commands",
    ],
  );
  run(
    "Compare lab regression-gate form, validation and engine response rendering",
    "pnpm",
    ["--dir", "apps/app", "exec", "vitest", "run", "src/pages/Compare.test.tsx"],
  );
  finish("regression gate verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

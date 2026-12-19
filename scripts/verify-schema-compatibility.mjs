import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "SQLite schema-version guard: fresh/empty databases initialize, current generations reopen, unversioned existing objects are refused, and future/negative versions fail without restamping or schema adoption; dataset manifest rejects an unknown schema version",
    "uv",
    [
      "run",
      "pytest",
      "-q",
      "tests/test_sqlite_schema_version.py",
      "tests/test_dataset_schema_version.py",
    ],
  );
  finish("schema compatibility verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

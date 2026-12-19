import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "Workspace onboarding API: authenticated uninitialized status, structured 409 for gated routes, validated initialize action, demo/empty workspace creation and idempotent retry",
    "uv",
    ["run", "pytest", "-q", "tests/test_api.py", "-k", "onboarding"],
  );
  run(
    "Workspace onboarding UI: route gate, demo setup, empty-workspace option, status refetch and setup error state",
    "pnpm",
    ["--dir", "apps/app", "exec", "vitest", "run", "src/components/WorkspaceGate.test.tsx", "src/components/SeedDemoAction.test.tsx"],
  );
  finish("workspace onboarding verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

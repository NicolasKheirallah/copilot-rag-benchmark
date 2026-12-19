import { finish, run } from "./lib/verify.mjs";

try {
  // The Playwright suite starts its own authenticated Python engine and
  // workspace (see apps/app/e2e/global-setup.ts). Build first so the server
  // always serves the exact current UI bundle.
  run("Build the production UI for the browser suite", "pnpm", ["--dir", "apps/app", "build"]);
  run("Playwright browser workflow and accessibility smoke tests", "pnpm", [
    "--dir",
    "apps/app",
    "exec",
    "playwright",
    "test",
  ]);
  finish("E2E verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

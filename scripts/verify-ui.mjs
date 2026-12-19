import { finish, run } from "./lib/verify.mjs";

try {
  run("Fluent UI unit and component tests", "pnpm", ["--dir", "apps/app", "test"]);
  run("Fluent UI TypeScript check", "pnpm", ["--dir", "apps/app", "typecheck"]);
  run("Fluent UI production build", "pnpm", ["--dir", "apps/app", "build"]);
  finish("UI verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

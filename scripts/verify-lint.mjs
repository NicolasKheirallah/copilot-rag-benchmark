import { finish, run } from "./lib/verify.mjs";

try {
  run(
    "Python static lint: Ruff E, F, I, UP, B and SIM rules over src, tests, scripts and project code",
    "uv",
    ["run", "ruff", "check", ".", "--no-cache"],
  );
  finish("python lint verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

import { finish, run } from "./lib/verify.mjs";

try {
  run("Python unit, scientific-validation, integration and CLI tests", "uv", ["run", "pytest", "-q"]);
  finish("python verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

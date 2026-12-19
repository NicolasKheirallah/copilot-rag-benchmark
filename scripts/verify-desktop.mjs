import { finish, run } from "./lib/verify.mjs";

try {
  run("Tauri Rust formatting check", "cargo", [
    "fmt",
    "--manifest-path",
    "apps/desktop/src-tauri/Cargo.toml",
    "--all",
    "--",
    "--check",
  ]);
  run("Tauri Rust clippy with warnings denied", "cargo", [
    "clippy",
    "--manifest-path",
    "apps/desktop/src-tauri/Cargo.toml",
    "--all-targets",
    "--",
    "-D",
    "warnings",
  ]);
  run("Tauri Rust scaffold check", "cargo", [
    "check",
    "--manifest-path",
    "apps/desktop/src-tauri/Cargo.toml",
  ]);
  run("Tauri Rust loopback URL validation unit test", "cargo", [
    "test",
    "--manifest-path",
    "apps/desktop/src-tauri/Cargo.toml",
    "--lib",
  ]);
  run("desktop launcher loopback validation, env-only handoff and cleanup tests", "uv", [
    "run",
    "pytest",
    "-q",
    "tests/test_desktop_launcher.py",
  ]);
  finish("desktop scaffold and launcher verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
}

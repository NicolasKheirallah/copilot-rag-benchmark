import { spawnSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");

export function run(label, command, args = [], options = {}) {
  console.log(`\n→ ${label}\n  ${command} ${args.join(" ")}`);
  const result = spawnSync(command, args, {
    cwd: options.cwd ?? repoRoot,
    env: { ...process.env, ...(options.env ?? {}) },
    encoding: "utf8",
    timeout: options.timeout ?? 900_000,
    maxBuffer: 64 * 1024 * 1024,
    shell: process.platform === "win32",
    stdio: options.capture ? "pipe" : "inherit",
  });
  if (result.error) {
    throw new Error(`${label} could not start: ${result.error.message}`);
  }
  if (result.status !== 0) {
    if (options.capture) {
      if (result.stdout) process.stderr.write(result.stdout);
      if (result.stderr) process.stderr.write(result.stderr);
    }
    throw new Error(
      `${label} failed with exit code ${result.status}${result.signal ? ` (signal ${result.signal})` : ""}.`,
    );
  }
  return result;
}

export function assert(condition, message) {
  if (!condition) throw new Error(`Verification assertion failed: ${message}`);
}

export function finish(marker) {
  console.log(`\n${marker}`);
}

import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { finish, run } from "./lib/verify.mjs";

const PIP_AUDIT_VERSION = "2.10.1";

let temporaryDirectory = null;
try {
  temporaryDirectory = fs.mkdtempSync(path.join(os.tmpdir(), "crab-dependency-audit-"));
  const requirements = path.join(temporaryDirectory, "requirements-audit.txt");
  run(
    "Export the frozen Python lock (all groups/extras, including dev tools)",
    "uv",
    [
      "export",
      "--frozen",
      "--no-hashes",
      "--no-emit-project",
      "--no-emit-workspace",
      "--no-emit-local",
      "--all-groups",
      "--all-extras",
      "--output-file",
      requirements,
    ],
  );
  run(
    "Audit resolved Python dependencies against OSV with pinned pip-audit " + PIP_AUDIT_VERSION,
    "uvx",
    [
      "pip-audit==" + PIP_AUDIT_VERSION,
      "--requirement",
      requirements,
      "--vulnerability-service",
      "osv",
      "--progress-spinner",
      "off",
    ],
  );
  run("Audit the production Node dependency graph against the registry advisories", "pnpm", [
    "--dir",
    "apps/app",
    "audit",
    "--prod",
  ]);
  run("Audit the full Node dependency graph, including dev-only tooling", "pnpm", [
    "--dir",
    "apps/app",
    "audit",
  ]);
  finish("dependency advisory audit passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
} finally {
  if (temporaryDirectory) {
    fs.rmSync(temporaryDirectory, { recursive: true, force: true });
  }
}

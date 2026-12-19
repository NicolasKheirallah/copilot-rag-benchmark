import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { assert, finish, repoRoot } from "./lib/verify.mjs";

function invoke(workspace, args, { expect = 0 } = {}) {
  const argv = [...args];
  if (!argv.includes("--json")) argv.push("--json");
  const result = spawnSync(
    "uv",
    ["run", "copilot-rag-benchmark", "-w", workspace, ...argv],
    {
      cwd: repoRoot,
      env: process.env,
      encoding: "utf8",
      timeout: 180_000,
      maxBuffer: 64 * 1024 * 1024,
      shell: process.platform === "win32",
    },
  );
  if (result.error) throw new Error(`CLI could not start: ${result.error.message}`);
  if (result.status !== expect) {
    throw new Error(
      `CLI command failed (wanted ${expect}, got ${result.status}): ${argv.join(" ")}\n${result.stdout}\n${result.stderr}`,
    );
  }
  let payload;
  try {
    payload = JSON.parse(result.stdout);
  } catch {
    throw new Error(`CLI did not return JSON for ${argv.join(" ")}:\n${result.stdout}\n${result.stderr}`);
  }
  return payload;
}

const workspace = fs.mkdtempSync(path.join(os.tmpdir(), "copilot-rag-cli-gate-"));
try {
  console.log(`→ Using clean temporary workspace ${workspace}`);
  const initialized = invoke(workspace, ["init", "--demo", "--json"]);
  assert(initialized.ok === true && initialized.demo_synthetic === true, "init did not seed the synthetic dataset");
  assert(initialized.demo_dataset === "synthetic-enterprise@1.0.0", "unexpected demo dataset identity");

  const validation = invoke(workspace, ["datasets", "validate", "synthetic-enterprise", "--json"]);
  assert(validation.valid === true, "synthetic dataset validation failed");
  const datasets = invoke(workspace, ["datasets", "list", "--json"]);
  assert(datasets.datasets.length === 1, "dataset inventory should contain the seeded dataset");

  const run = invoke(workspace, [
    "run",
    "--provider",
    "local-bm25",
    "--provider",
    "local-hybrid",
    "--k",
    "5",
    "--concurrency",
    "2",
    "--name",
    "CLI gate demonstration",
    "--json",
  ]);
  assert(run.ok === true && run.status === "completed", `benchmark did not complete: ${run.status}`);
  assert(run.counts.completed === 54 && run.counts.failed === 0, "expected 27 queries × 2 local providers to complete");
  assert(run.preflight.comparability.status === "comparable", "local comparison should be comparable");
  assert(run.preflight.comparability.rankings_allowed === true, "local comparison should allow rankings");
  const runId = run.run_id;
  console.log(`  ✓ completed real local benchmark ${runId} (54/54 calls)`);

  const shown = invoke(workspace, ["runs", "show", runId, "--json"]);
  assert(shown.ok === true && shown.run.status === "completed", "runs show did not return completed run");
  assert(shown.providers.length === 2, "runs show should list both providers");
  const refusedResume = invoke(workspace, ["runs", "resume", runId, "--json"], { expect: 2 });
  assert(refusedResume.ok === false, "resuming a completed run must be refused");
  const shownAfter = invoke(workspace, ["runs", "show", runId, "--json"]);
  assert(shownAfter.totals.calls_completed === 54 && shownAfter.totals.calls_failed === 0, "refused resume must not replay calls");
  assert(shownAfter.run.status === "completed", "refused resume must not change run status");
  console.log("  ✓ terminal resume refusal leaves completed evidence unchanged");

  const comparison = invoke(workspace, [
    "compare",
    runId,
    "local-bm25",
    runId,
    "local-hybrid",
    "--metric",
    "ndcg@5",
    "--gate-metric",
    "ndcg@5",
    "--json",
  ]);
  assert(comparison.ok === true && comparison.status === "comparable", "CLI comparison was not comparable");
  assert(comparison.rankings_allowed === true, "CLI comparison should allow rankings");
  assert(comparison.metrics["ndcg@5"].n === 27, "paired nDCG@5 should have 27 paired queries");
  assert(typeof comparison.metrics["ndcg@5"].difference === "number", "paired difference missing");
  assert(comparison.regression_gate !== undefined, "regression gate block missing");
  console.log("  ✓ paired provider comparison returned numeric differences and paired n");

  const reportDir = path.join(workspace, "exports");
  for (const format of ["html", "md", "json", "csv"]) {
    const output = path.join(reportDir, `verification.${format}`);
    const receipt = invoke(workspace, [
      "report",
      runId,
      "--format",
      format,
      "--output",
      output,
      "--json",
    ]);
    assert(receipt.ok === true && fs.existsSync(output), `${format} report was not written`);
    assert(fs.statSync(output).size === receipt.bytes, `${format} report size mismatch`);
  }
  const html = fs.readFileSync(path.join(reportDir, "verification.html"), "utf8");
  assert(html.toLowerCase().startsWith("<!doctype html>"), "HTML report is not a complete document");
  assert(!html.toLowerCase().includes("<script"), "HTML report must not contain scripts");
  assert(/Synthetic/i.test(html) && /not evidence of real/i.test(html), "HTML report lacks synthetic-data warning");
  const jsonReport = JSON.parse(fs.readFileSync(path.join(reportDir, "verification.json"), "utf8"));
  assert(jsonReport.run_id === runId, "JSON report is for a different run");
  assert(!JSON.stringify(jsonReport).includes('"raw_response"'), "JSON report leaked raw_response");
  console.log("  ✓ HTML, Markdown, JSON, and CSV reports written; HTML is script-free and JSON has no raw payloads");

  const exports = invoke(workspace, ["datasets", "export", "synthetic-enterprise", "--format", "json", "--output", path.join(workspace, "dataset-export"), "--json"]);
  assert(exports.files.includes("dataset.json"), "dataset export missing dataset.json");
  console.log("  ✓ portable dataset export completed");
  finish("CLI workflow verification passed");
} catch (error) {
  console.error(`\n${error.message}`);
  process.exitCode = 1;
} finally {
  fs.rmSync(workspace, { recursive: true, force: true });
}

import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { createRequire } from "node:module";
import { rmSync } from "node:fs";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test, type Page } from "@playwright/test";

const require = createRequire(import.meta.url);
const axePath = require.resolve("axe-core/axe.min.js");
const token = process.env.COPILOT_E2E_TOKEN ?? "playwright-local-session-token";
const repoRoot = fileURLToPath(new URL("../../../", import.meta.url));
const smokeRules = [
  "aria-allowed-attr",
  "aria-valid-attr-value",
  "aria-required-children",
  "aria-required-parent",
  "button-name",
  "document-title",
  "html-has-lang",
  "image-alt",
  "label",
  "link-name",
  "landmark-one-main",
  "page-has-heading-one",
  "landmark-unique",
];

async function waitForOnboardingHealth(url: string, child: ReturnType<typeof spawn>): Promise<void> {
  const deadline = Date.now() + 40_000;
  let lastError: unknown = null;
  while (Date.now() < deadline) {
    if (child.exitCode !== null) throw new Error(`Onboarding engine exited early (${child.exitCode}).`);
    try {
      const response = await fetch(url, { headers: { Authorization: `Bearer ${token}` } });
      if (response.ok) {
        const payload = (await response.json()) as { service?: string };
        if (payload.service === "copilot-rag-benchmark") return;
      }
      lastError = new Error(`health returned HTTP ${response.status}`);
    } catch (error) {
      lastError = error;
    }
    await new Promise((resolve) => setTimeout(resolve, 250));
  }
  throw new Error(`Onboarding engine never became healthy: ${String(lastError)}`);
}

async function startFakeLlmEndpoint(): Promise<{
  url: string;
  requests: () => number;
  close: () => Promise<void>;
}> {
  let requestCount = 0;
  const server = createServer((request, response) => {
    let raw = "";
    request.setEncoding("utf8");
    request.on("data", (chunk: string) => {
      raw += chunk;
    });
    request.on("end", () => {
      requestCount += 1;
      try {
        if (request.method !== "POST" || request.url !== "/v1/chat/completions") {
          response.writeHead(404, { "Content-Type": "application/json" });
          response.end(JSON.stringify({ error: "not found" }));
          return;
        }
        const body = JSON.parse(raw) as { messages: Array<{ content: string }> };
        const payload = JSON.parse(body.messages[1].content) as {
          question?: string;
          answer?: string;
          evidence?: Array<{ text?: string; evidence_id?: string }>;
          claims?: Array<{ claim_id?: string }>;
        };
        let content: string;
        if (typeof payload.answer === "string") {
          const evidenceIds = (payload.evidence ?? [])
            .map((item) => item.evidence_id)
            .filter((value): value is string => typeof value === "string");
          content = JSON.stringify({
            claims: (payload.claims ?? []).map((claim) => ({
              claim_id: claim.claim_id ?? "",
              verdict: evidenceIds.length ? "supported" : "unsupported",
              evidence_ids: evidenceIds.length ? [evidenceIds[0]] : [],
              reason: "Playwright fake judge reason.",
            })),
            answer_relevance: { ordinal: 3, reason: "Playwright fake judge relevance reason." },
          });
        } else {
          const evidence = payload.evidence ?? [];
          content =
            evidence.length === 0
              ? JSON.stringify({ status: "abstained", answer_text: "", claims: [] })
              : JSON.stringify({
                  status: "answered",
                  answer_text: `Playwright fake LLM answer for ${payload.question ?? ""}`,
                  claims: [
                    {
                      text: "Playwright fake LLM claim with two cited evidence items.",
                      citations: [
                        { hit_rank: 1, quote: (evidence[0].text ?? "").slice(0, 80) },
                        ...(evidence[1]?.text
                          ? [{ hit_rank: 2, quote: evidence[1].text.slice(0, 80) }]
                          : []),
                      ],
                    },
                  ],
                });
        }
        response.writeHead(200, { "Content-Type": "application/json" });
        response.end(
          JSON.stringify({
            id: "resp-playwright-llm",
            choices: [{ index: 0, message: { role: "assistant", content } }],
            usage: { prompt_tokens: 20, completion_tokens: 8, total_tokens: 28 },
          }),
        );
      } catch {
        response.writeHead(500, { "Content-Type": "application/json" });
        response.end(JSON.stringify({ error: "fake generation endpoint failed" }));
      }
    });
  });
  await new Promise<void>((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => resolve());
  });
  const address = server.address();
  if (address === null || typeof address === "string") throw new Error("Fake LLM server has no TCP port.");
  return {
    url: `http://127.0.0.1:${address.port}/v1/chat/completions`,
    requests: () => requestCount,
    close: async () => {
      server.closeAllConnections();
      await new Promise<void>((resolve, reject) => server.close((error) => (error ? reject(error) : resolve())));
    },
  };
}

async function login(page: Page): Promise<void> {
  await page.goto(`/?token=${token}`, { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { level: 1, name: "Overview" })).toBeVisible();
  await expect(page).not.toHaveURL(/token=/);
}

async function axeSmoke(page: Page, label: string): Promise<void> {
  await page.addScriptTag({ path: axePath });
  const violations = await page.evaluate(
    async ({ rules }) => {
      const axe = (window as unknown as { axe: { run: (context: Document, options: unknown) => Promise<{ violations: unknown[] }> } }).axe;
      const result = await axe.run(document, {
        runOnly: { type: "rule", values: rules },
        resultTypes: ["violations"],
      });
      return result.violations;
    },
    { rules: smokeRules },
  );
  expect(violations, `${label} accessibility smoke violations: ${JSON.stringify(violations, null, 2)}`).toEqual([]);
}

test("empty-state Overview, Provider Manager, Evaluation Lab, and command palette are usable", async ({ page }) => {
  await login(page);
  await expect(page.getByText("No completed benchmark yet")).toBeVisible();
  await expect(page.getByRole("link", { name: "Overview", exact: true })).toBeVisible();
  await axeSmoke(page, "Overview (empty state)");

  await page.getByRole("link", { name: "Providers", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Provider Manager" })).toBeVisible();
  await expect(page.getByText("Documented capability is not the same as live verification")).toBeVisible();
  await expect(page.getByText("Live tenant unverified").first()).toBeVisible();
  await expect(page.getByText("Fixture mode available").first()).toBeVisible();
  await expect(page.getByText("Runnable now").first()).toBeVisible();
  await expect(page.getByText("Setup required").first()).toBeVisible();
  // The local reference cards must not pretend to be Microsoft retrievers.
  await expect(page.getByRole("heading", { name: "BM25 baseline", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Work IQ retrieve", exact: true })).toBeVisible();

  await page.getByRole("link", { name: "Evaluation Lab", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Evaluation Lab" })).toBeVisible();
  await expect(
    page.getByText("Deterministic checks and stored judge estimates are separate").first(),
  ).toBeVisible();
  await expect(page.getByText("No run with completed retrieval evidence yet")).toBeVisible();
  await expect(page.getByText(/never enter deterministic metrics or rankings/).first()).toBeVisible();

  await page.getByRole("link", { name: "Overview", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Overview" })).toBeVisible();
  await page.keyboard.press(process.platform === "darwin" ? "Meta+K" : "Control+K");
  await expect(page.getByRole("dialog")).toBeVisible();
  const commandInput = page.getByRole("combobox", { name: "Search commands" });
  await expect(commandInput).toBeFocused();
  await commandInput.fill("providers");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/providers$/);
  await expect(page.getByRole("heading", { level: 1, name: "Provider Manager" })).toBeVisible();

  // Direct deep links carrying the launch token must still strip it from the
  // address bar, even when the route was opened directly rather than via SPA nav.
  await page.goto(`/compare?token=${token}`, { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { level: 1, name: "Compare" })).toBeVisible();
  await expect(page).not.toHaveURL(/token=/);

  await page.getByRole("link", { name: "Settings", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Settings" })).toBeVisible();
  await page.getByRole("radio", { name: "Dark", exact: true }).check();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await axeSmoke(page, "Settings in dark theme");
  await page.reload({ waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { level: 1, name: "Settings" })).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.getByRole("radio", { name: "High contrast", exact: true }).check();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "high-contrast");
  await axeSmoke(page, "Settings in high contrast");
  await page.getByRole("radio", { name: "Light", exact: true }).check();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
});

test("builder → run → evidence inspection → compare → reports works with accessibility smoke checks", async ({ page }) => {
  test.setTimeout(180_000);
  await login(page);
  await page.getByRole("link", { name: "Benchmarks", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Benchmark Builder" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "1. Select a dataset", exact: true })).toBeVisible();
  await expect(page.getByText("Synthetic · not enterprise evidence")).toBeVisible();
  await page.getByRole("button", { name: "Continue", exact: true }).click();

  await expect(page.getByRole("heading", { name: "2. Select providers", exact: true })).toBeVisible();
  const selectedProviders = page.locator('.selection-card input[type="checkbox"]:checked');
  await expect(selectedProviders).toHaveCount(2);
  await page.getByRole("button", { name: "Continue", exact: true }).click();

  await expect(page.getByRole("heading", { name: "3. Retrieval and result limit", exact: true })).toBeVisible();
  await page.locator("#builder-k").fill("5");
  await page.getByRole("button", { name: "Continue", exact: true }).click();

  await expect(page.getByRole("heading", { name: "4. Evaluation metrics", exact: true })).toBeVisible();
  await expect(page.getByText("Grounded-answer metrics are not part of this run")).toBeVisible();
  await page.getByRole("button", { name: "Continue", exact: true }).click();

  await expect(page.getByRole("heading", { name: "5. Execution and evidence capture", exact: true })).toBeVisible();
  await page.locator("#builder-name").fill("Playwright UI benchmark");
  await page.getByRole("button", { name: "Continue", exact: true }).click();

  await expect(page.getByRole("heading", { name: "6. Review comparability and run", exact: true })).toBeVisible();
  await expect(page.getByText("12 passed checks")).toBeVisible({ timeout: 20_000 });
  const start = page.getByRole("button", { name: "Start benchmark", exact: true });
  await expect(start).toBeEnabled({ timeout: 20_000 });
  await start.click();

  await expect(page).toHaveURL(/\/runs\/run_/, { timeout: 20_000 });
  const runId = page.url().match(/\/runs\/([^/?#]+)/)?.[1];
  expect(runId).toBeTruthy();
  await expect(page.getByRole("heading", { level: 1, name: "Playwright UI benchmark" })).toBeVisible();
  await expect(page.getByText("Query explorer", { exact: false }).first()).toBeVisible({ timeout: 45_000 });
  await expect(page.getByText("Comparable", { exact: true }).first()).toBeVisible();
  await expect(page.locator("table caption", { hasText: "Retrieval and reliability summary by provider" })).toBeAttached();
  await page.screenshot({ path: "test-results/run-dashboard.png", fullPage: false });
  await axeSmoke(page, "Run dashboard");

  // Query Inspector: evidence, metrics, and the raw/trace view open from the table.
  await page.getByRole("button", { name: /^Inspect query:/ }).first().click();
  await expect(page.getByRole("dialog", { name: "Query inspector" })).toBeVisible();
  await expect(page.getByText("Retrieved results (5 within top-5)")).toBeVisible();
  await expect(page.getByText("Judged relevant", { exact: false }).first()).toBeVisible();
  await page.waitForTimeout(700);
  await page.screenshot({ path: "test-results/query-inspector.png", fullPage: false });
  await page.getByRole("tab", { name: "Metrics", exact: true }).click();
  await expect(page.getByText("Per-query metrics by provider")).toBeVisible();
  await page.getByRole("tab", { name: /Trace/ }).click();
  await expect(page.getByText(/execution trace/).first()).toBeVisible();
  await expect(page.getByText("Client latency").first()).toBeVisible();
  await page.getByRole("button", { name: "Close query inspector" }).click();
  await expect(page.getByRole("dialog", { name: "Query inspector" })).toBeHidden();

  // Compare is prefilled from the run dashboard with both local providers.
  const compare = page.getByRole("button", { name: "Compare", exact: true });
  await expect(compare).toBeEnabled();
  await compare.click();
  await expect(page).toHaveURL(/\/compare/);
  await expect(page.getByRole("heading", { level: 1, name: "Compare" })).toBeVisible();
  await expect(page.getByRole("heading", { name: /BM25 baseline.*Hybrid RRF baseline/ })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByRole("heading", { name: "Metric differences", exact: true })).toBeVisible();
  await expect(page.getByText("Paired difference (right − left)", { exact: false }).first()).toBeVisible();
  await expect(page.getByText("Query-level disagreements", { exact: true }).first()).toBeVisible();
  await expect(
    page
      .getByRole("table", { name: /Paired metric differences with bootstrap confidence intervals/ })
      .getByRole("rowheader", { name: "nDCG@5", exact: true }),
  ).toBeVisible();
  const powerDisclosure = page.getByText("Power & MDE planning", { exact: true });
  await expect(powerDisclosure).toBeVisible();
  await powerDisclosure.click();
  await expect(page.getByText(/MDE at n=\d+ is/).first()).toBeVisible();
  await axeSmoke(page, "Compare");
  await page.screenshot({ path: "test-results/compare.png", fullPage: false });

  await page.getByRole("link", { name: "Reports", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Reports" })).toBeVisible();
  const preview = page.locator("iframe.report-preview-frame");
  await expect(preview).toBeVisible({ timeout: 20_000 });
  const reportFrame = page.frameLocator("iframe.report-preview-frame");
  await expect(reportFrame.locator("body")).toContainText("Executive summary");
  await expect(reportFrame.locator("body")).toContainText("Playwright UI benchmark");
  expect(await reportFrame.locator("script").count()).toBe(0);
  await axeSmoke(page, "Reports");
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: "test-results/reports.png", fullPage: false });

  await page.getByRole("tab", { name: "Markdown", exact: true }).click();
  await expect(page.locator("pre.report-preview-pre")).toContainText("Benchmark report");
  await expect(page.locator("pre.report-preview-pre")).toContainText("Synthetic data warning");

  // Evaluation Lab: import a synthetic answer artifact for every selected query and evaluate it.
  // This exercises the real API persistence path and the deterministic result renderer.
  await page.getByRole("link", { name: "Evaluation Lab", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Run an answer-artifact evaluation" })).toBeVisible();
  const runResponse = await page.request.get(`/api/runs/${runId}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  expect(runResponse.ok()).toBeTruthy();
  const runDetail = (await runResponse.json()) as {
    query_results: Array<{ query_id: string }>;
  };
  const answerArtifact = {
    schema_version: "1.0",
    producer: { kind: "playwright-synthetic-fixture" },
    answers: runDetail.query_results.map((row) => ({
      query_id: row.query_id,
      status: "answered",
      answer_text: "Synthetic proof-of-flow answer for the Playwright evaluation fixture.",
      claims: [
        {
          id: "claim-1",
          text: "Synthetic claim.",
          citations: [{ hit_rank: 1 }],
        },
      ],
    })),
  };
  await page.getByLabel("Answer-artifact JSON").setInputFiles({
    name: "playwright-answers.json",
    mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify(answerArtifact)),
  });
  await expect(page.getByText(/27 answer artifacts/)).toBeVisible();
  await page.getByRole("button", { name: "Evaluate answers", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Stored answer evaluation" })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("Citation in-context rate")).toBeVisible();
  await expect(page.getByText("Full coverage", { exact: true }).first()).toBeVisible();
  await expect(page.getByText(/27 answers · full coverage/)).toBeVisible();
  await axeSmoke(page, "Evaluation Lab result");
  await page.screenshot({ path: "test-results/evaluation-lab.png", fullPage: false });

  // Extractive baseline: generate in the real engine, download and inspect the
  // answer-artifact document, then evaluate it through the same stored path.
  await page.getByRole("button", { name: "Generate extractive answers", exact: true }).click();
  await expect(page.getByText("Extractive baseline answers loaded")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText(/Generated 27 answers:/)).toBeVisible();
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("button", { name: "Download generated answers JSON", exact: true }).click(),
  ]);
  expect(download.suggestedFilename()).toBe("extractive-answers.json");
  const downloadedPath = await download.path();
  expect(downloadedPath).toBeTruthy();
  const downloaded = JSON.parse(await readFile(downloadedPath as string, "utf8")) as {
    schema_version: string;
    producer: { generator: { id: string } };
    answers: Array<{ claims?: Array<{ text?: string }> }>;
  };
  expect(downloaded.schema_version).toBe("1.0");
  expect(downloaded.producer.generator.id).toBe("deterministic-extractive-answer-v1");
  expect(downloaded.answers).toHaveLength(27);
  const firstGeneratedQuote = downloaded.answers.flatMap((answer) => answer.claims ?? [])[0]?.text;
  expect(firstGeneratedQuote).toBeTruthy();
  await page.locator("summary", { hasText: "Review generated answers (27)" }).click();
  await expect(page.getByText(firstGeneratedQuote as string).first()).toBeVisible();
  const generatedEvaluationResponse = page.waitForResponse(
    (response) =>
      response.url().includes(`/api/runs/${runId}/answer-evaluations`) &&
      response.request().method() === "POST",
  );
  await page.getByRole("button", { name: "Evaluate answers", exact: true }).click();
  expect((await generatedEvaluationResponse).status()).toBe(201);
  await page.locator("summary", { hasText: "Evaluator identity, producer metadata and limitations" }).click();
  await expect(page.locator("body")).toContainText("deterministic-extractive-answer-baseline");

  // Optional LLM answer generation: a fake loopback OpenAI-compatible server returns
  // valid two-citation answers. This exercises the real API, consent-gated panel,
  // multi-citation review, download and evaluate handoff without any external call.
  const fakeLlm = await startFakeLlmEndpoint();
  try {
    await page.getByLabel("LLM endpoint URL").fill(fakeLlm.url);
    await page.getByLabel("LLM model identifier").fill("playwright-fake-llm");
    const generateWithLlm = page.getByRole("button", { name: "Generate with LLM endpoint", exact: true });
    await expect(generateWithLlm).toBeDisabled();
    await page.getByLabel(/I confirm the selected questions and recorded evidence may be sent/).check();
    await expect(generateWithLlm).toBeEnabled();
    const llmGenerationResponse = page.waitForResponse(
      (response) =>
        response.url().includes(`/api/runs/${runId}/llm-answers`) &&
        response.request().method() === "POST",
    );
    await generateWithLlm.click();
    expect((await llmGenerationResponse).status()).toBe(200);
    await expect(page.getByText("LLM-generated answers loaded")).toBeVisible({ timeout: 30_000 });
    await expect(page.getByText("LLM-generated answers from the configured endpoint")).toBeVisible();
    await expect(page.getByText(/Generated 27\/27 answers: 27 answered, 0 abstained, 27 generated claim/)).toBeVisible();
    await page.locator("summary", { hasText: "Review generated LLM answers (27)" }).click();
    await expect(
      page.getByText("Playwright fake LLM claim with two cited evidence items.").first(),
    ).toBeVisible();
    await expect(page.getByText(/rank 1, 2/).first()).toBeVisible();
    await axeSmoke(page, "Evaluation Lab after LLM generation");
    await page.screenshot({ path: "test-results/evaluation-lab-llm-generation.png", fullPage: false });
    const [llmDownload] = await Promise.all([
      page.waitForEvent("download"),
      page.getByRole("button", { name: "Download LLM generated answers JSON", exact: true }).click(),
    ]);
    expect(llmDownload.suggestedFilename()).toBe("llm-generated-answers.json");
    const llmEvaluationResponse = page.waitForResponse(
      (response) =>
        response.url().includes(`/api/runs/${runId}/answer-evaluations`) &&
        response.request().method() === "POST",
    );
    await page.getByRole("button", { name: "Evaluate answers", exact: true }).click();
    expect((await llmEvaluationResponse).status()).toBe(201);
    await expect(page.getByRole("heading", { name: "Stored answer evaluation" })).toBeVisible();
    await page.locator("summary", { hasText: "Evaluator identity, producer metadata and limitations" }).click();
    await expect(page.locator("body")).toContainText("openai-compatible-llm-answer-generator-v1");

    // LLM judge creation: reuse the loaded LLM answers and the same fake loopback server.
    await page.getByLabel("Judge endpoint URL").fill(fakeLlm.url);
    await page.getByLabel("Judge model identifier").fill("playwright-fake-judge");
    await page.getByLabel("Judge repeats (1–10)").fill("2");
    const runJudge = page.getByRole("button", { name: "Run LLM judge on loaded answers", exact: true });
    await expect(runJudge).toBeDisabled();
    await page
      .getByLabel(/I confirm the loaded answer artifact, its claims and the recorded evidence may be sent/)
      .check();
    await expect(runJudge).toBeEnabled();
    const judgeCreationResponse = page.waitForResponse(
      (response) =>
        response.url().includes(`/api/runs/${runId}/judge-evaluations`) &&
        response.request().method() === "POST",
    );
    await runJudge.click();
    expect((await judgeCreationResponse).status()).toBe(201);
    await expect(page.getByText("LLM-judge evaluation stored")).toBeVisible({ timeout: 30_000 });
    await expect(page.getByText("Faithfulness (claim support)").first()).toBeVisible();
    await expect(page.getByText(/2 repeats · prompt judge-rubric-v1/).first()).toBeVisible();
    await axeSmoke(page, "Evaluation Lab after judge creation");
    await page.screenshot({ path: "test-results/evaluation-lab-judge-creation.png", fullPage: false });
    expect(fakeLlm.requests()).toBe(81);
  } finally {
    await fakeLlm.close();
  }

  // Results in primary navigation opens the latest completed run dashboard.
  await page.getByRole("link", { name: "Results", exact: true }).click();
  await expect(page).toHaveURL(/\/runs\/run_/);
  await expect(page.getByRole("heading", { level: 1, name: "Playwright UI benchmark" })).toBeVisible();
  await expect(page.getByRole("tab", { name: "Methods & limitations", exact: true })).toBeVisible();

  // Revisit Reports after the LLM-judge evaluation was stored: the report must surface its
  // clearly separated supplement, and the rendered report HTML gets an axe smoke check.
  await page.getByRole("link", { name: "Reports", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Reports" })).toBeVisible();
  await expect(page.locator("iframe.report-preview-frame")).toBeVisible({ timeout: 20_000 });
  const evaluationReportFrame = page.frameLocator("iframe.report-preview-frame");
  await expect(
    evaluationReportFrame.getByRole("heading", { name: "Supplementary answer-artifact evaluations" }),
  ).toBeVisible();
  await expect(evaluationReportFrame.locator("body")).toContainText("Deterministic answer evaluations");
  await expect(evaluationReportFrame.locator("body")).toContainText("Citation in-context rate");
  await expect(evaluationReportFrame.locator("body")).toContainText("Uncalibrated LLM-judge estimates");
  await expect(evaluationReportFrame.locator("body")).toContainText("Faithfulness (claim support)");
  await expect(evaluationReportFrame.locator("body")).toContainText("Repeats valid / planned");
  expect(await evaluationReportFrame.locator("script").count()).toBe(0);
  await axeSmoke(page, "Reports with stored evaluation supplement");
  await page.screenshot({ path: "test-results/reports-evaluation-supplement.png", fullPage: false });
  const reportHtml = await page.evaluate(async (id) => {
    const sessionToken = sessionStorage.getItem("crab.session.token");
    const response = await fetch(`/api/runs/${encodeURIComponent(id)}/report?format=html`, {
      headers: { Authorization: `Bearer ${sessionToken ?? ""}` },
    });
    if (!response.ok) throw new Error(`Report fetch failed: ${response.status}`);
    return response.text();
  }, runId);
  expect(reportHtml).toContain("Supplementary answer-artifact evaluations");
  await page.setContent(reportHtml);
  await expect(
    page.getByRole("heading", { name: "Supplementary answer-artifact evaluations" }),
  ).toBeVisible();
  await axeSmoke(page, "Rendered report HTML with evaluation supplement");

  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1, name: "Overview" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Latest benchmark", exact: true })).toBeVisible();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: "test-results/overview.png", fullPage: false });
});


test("first-run browser onboarding creates an empty workspace and loads the demo from Overview", async ({ browser }) => {
  test.setTimeout(120_000);
  const port = Number(process.env.COPILOT_E2E_PORT ?? "8811") + 1;
  const workspace = path.join(repoRoot, ".e2e", "playwright-onboarding");
  rmSync(workspace, { recursive: true, force: true });
  const child = spawn(
    "uv",
    [
      "run",
      "copilot-rag-benchmark",
      "-w",
      workspace,
      "serve",
      "--port",
      String(port),
      "--ui-dir",
      "apps/app/dist",
      "--token",
      token,
      "--no-open",
    ],
    { cwd: repoRoot, env: { ...process.env, COPILOT_RAG_BENCHMARK_HOME: workspace }, stdio: "ignore" },
  );
  try {
    await waitForOnboardingHealth(`http://127.0.0.1:${port}/api/health`, child);
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
    try {
      const onboarding = await context.newPage();
      await onboarding.goto(`http://127.0.0.1:${port}/?token=${token}`, { waitUntil: "domcontentloaded" });
      await expect(onboarding.getByRole("heading", { level: 1, name: "Set up this local workspace" })).toBeVisible();
      await expect(onboarding).not.toHaveURL(/token=/);
      const demoChoice = onboarding.getByRole("checkbox", { name: /Seed the deterministic synthetic/ });
      await expect(demoChoice).toBeChecked();
      await axeSmoke(onboarding, "Workspace setup gate");
      await onboarding.screenshot({ path: "test-results/workspace-onboarding.png", fullPage: false });
      await demoChoice.uncheck();
      await onboarding.getByRole("button", { name: "Create empty workspace" }).click();
      await expect(onboarding.getByRole("heading", { level: 1, name: "Overview" })).toBeVisible({ timeout: 30_000 });
      await expect(onboarding.getByText("This workspace has no datasets yet")).toBeVisible();
      await onboarding.getByRole("button", { name: "Load synthetic demo dataset" }).click();
      await expect(onboarding.getByText("27 queries · 52 documents · 99 judgments")).toBeVisible();
      await expect(onboarding.getByText("No completed benchmark yet")).toBeVisible();
    } finally {
      await context.close();
    }
  } finally {
    child.kill("SIGTERM");
    await Promise.race([
      new Promise<void>((resolve) => child.once("exit", () => resolve())),
      new Promise<void>((resolve) => setTimeout(resolve, 5000)),
    ]);
    if (child.exitCode === null) child.kill("SIGKILL");
    rmSync(workspace, { recursive: true, force: true });
  }
});

test("datasets generator, canonical JSON download/import, and accessibility smoke work in the browser", async ({ page }) => {
  test.setTimeout(120_000);
  await login(page);
  await page.getByRole("link", { name: "Datasets", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Datasets" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Generate synthetic dataset", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Import dataset JSON", exact: true })).toBeVisible();

  await page.getByRole("textbox", { name: "Dataset ID", exact: true }).fill("e2e-dataset");
  await page.getByRole("textbox", { name: "Dataset version", exact: true }).fill("0.1.0");
  await page.getByRole("spinbutton", { name: "Generator seed", exact: true }).fill("1234");
  await page.getByRole("button", { name: "Generate synthetic dataset", exact: true }).click();
  await expect(page.getByText("Synthetic dataset generated", { exact: true })).toBeVisible();
  await expect(page.getByText(/52 documents, 27 queries, 99 judgments/)).toBeVisible();
  await expect(page.getByRole("row", { name: /e2e-dataset@0\.1\.0/ })).toBeVisible();
  await axeSmoke(page, "Datasets with generator and import controls");

  await page.getByRole("button", { name: "Open generated dataset", exact: true }).click();
  await expect(page).toHaveURL(/\/datasets\/e2e-dataset\?version=0.1\.0$/);
  await expect(page.getByRole("heading", { level: 1, name: "Synthetic Enterprise Retrieval Suite" })).toBeVisible();
  await expect(page.getByText("Showing 52 of 52 matching documents", { exact: true })).toBeVisible();

  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download dataset JSON", exact: true }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("e2e-dataset-0.1.0.dataset.json");
  const downloadPath = await download.path();
  expect(downloadPath).toBeTruthy();
  const exported = JSON.parse(await readFile(downloadPath as string, "utf8")) as {
    manifest: { id: string; version: string; synthetic: boolean };
    documents: unknown[];
    queries: { id: string; text: string }[];
    judgments: { query_id: string; grade: number }[];
  };
  expect(exported.manifest.id).toBe("e2e-dataset");
  expect(exported.manifest.version).toBe("0.1.0");
  expect(exported.manifest.synthetic).toBe(true);
  expect(exported.documents).toHaveLength(52);
  expect(exported.queries).toHaveLength(27);
  expect(exported.judgments).toHaveLength(99);

  const missingPositiveQueryId = exported.judgments.find((judgment) => judgment.grade > 0)?.query_id;
  expect(missingPositiveQueryId).toBeTruthy();
  for (const judgment of exported.judgments) {
    if (judgment.query_id === missingPositiveQueryId) judgment.grade = 0;
  }
  expect(exported.judgments).toHaveLength(99);
  exported.manifest.id = "e2e-imported";
  exported.manifest.version = "0.2.0";
  await page.goto("/datasets");
  await expect(page.getByRole("heading", { level: 1, name: "Datasets" })).toBeVisible();
  await page.locator("#dataset-import-file").setInputFiles({
    name: "e2e-imported.json",
    mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify(exported), "utf8"),
  });
  await expect(page.getByText("Dataset imported", { exact: true })).toBeVisible();
  await expect(page.getByText(/52 documents, 27 queries, 99 judgments/)).toBeVisible();
  await page.getByRole("button", { name: "Open imported dataset", exact: true }).click();
  await expect(page).toHaveURL(/\/datasets\/e2e-imported\?version=0\.2\.0$/);
  await expect(page.getByText("e2e-imported@0.2.0", { exact: true })).toBeVisible();
  await axeSmoke(page, "Imported dataset detail");
  await page.getByRole("tab", { name: "Relevance coverage", exact: true }).click();
  await expect(page.getByText("Showing 27 of 27 queries", { exact: true })).toBeVisible();
  await page.getByRole("checkbox", { name: "Missing positive judgment only", exact: true }).click();
  await expect(page.getByText("Showing 1 of 27 queries", { exact: true })).toBeVisible();
  const missingQuery = exported.queries.find((query) => query.id === missingPositiveQueryId);
  expect(missingQuery).toBeTruthy();
  await expect(page.getByText(missingQuery?.text ?? "unreachable", { exact: true })).toBeVisible();
  await page.getByRole("textbox", { name: "Search relevance coverage", exact: true }).fill("no-such-query-or-document");
  await expect(page.getByText("Showing 0 of 27 queries", { exact: true })).toBeVisible();
  await expect(page.getByText("No query matches these relevance filters", { exact: true })).toBeVisible();
  await axeSmoke(page, "Relevance coverage with active filters");
});

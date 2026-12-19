import { expect, test } from "@playwright/test";

const token = process.env.COPILOT_E2E_TOKEN ?? "playwright-local-session-token";

test("production CSP allows the shell, lazy routes, run charts and report preview", async ({ page, request }) => {
  const violations: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error" && message.text().includes("Content Security Policy")) {
      violations.push(message.text());
    }
  });
  page.on("pageerror", (error) => violations.push(`pageerror: ${error.message}`));

  const headers = { Authorization: `Bearer ${token}` };
  const payload = {
    dataset_id: "synthetic-enterprise",
    dataset_version: "1.0.0",
    name: "Production CSP browser probe",
    k: 5,
    concurrency: 1,
    bootstrap_samples: 100,
    store_raw_responses: false,
    providers: [{ provider: "local-bm25" }],
  };
  const preflight = await request.post("/api/benchmarks/preflight", { headers, data: payload });
  expect(preflight.status()).toBe(200);
  const started = await request.post("/api/benchmarks", { headers, data: payload });
  expect(started.status()).toBe(202);
  const startedPayload = (await started.json()) as { job_id: string; run_id: string };
  await expect
    .poll(async () => {
      const response = await request.get(`/api/jobs/${startedPayload.job_id}`, { headers });
      if (response.status() !== 200) return "request-failed";
      return ((await response.json()) as { job: { status: string } }).job.status;
    }, { timeout: 60_000 })
    .toBe("settled");

  await page.goto(`/?token=${token}`, { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { level: 1, name: "Overview" })).toBeVisible();
  await page.goto(`/runs/${startedPayload.run_id}`, { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  // Charts render from lazy route chunks; wait until the dashboard has settled.
  await expect(page.getByText(/Benchmark run/i).first()).toBeVisible();
  await expect(page.locator("main svg").first()).toBeVisible();
  await page.goto(`/reports?run=${startedPayload.run_id}`, { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByText(/Self-contained, script-free reports/i)).toBeVisible();
  const preview = page.getByRole("region", { name: "HTML report preview" });
  await expect(preview).toBeVisible({ timeout: 30_000 });
  await expect(preview.locator("iframe")).toBeAttached();
  expect(violations).toEqual([]);
});

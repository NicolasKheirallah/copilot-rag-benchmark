import { defineConfig } from "@playwright/test";

const port = Number(process.env.COPILOT_E2E_PORT ?? "8811");

export default defineConfig({
  testDir: "./e2e",
  testMatch: "**/*.spec.ts",
  timeout: 120_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  globalSetup: "./e2e/global-setup.ts",
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    viewport: { width: 1440, height: 1000 },
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    actionTimeout: 20_000,
    navigationTimeout: 30_000,
    bypassCSP: true,
  },
  projects: [
    { name: "desktop", testIgnore: "**/responsive.spec.ts" },
    {
      name: "responsive-tablet",
      testMatch: "**/responsive.spec.ts",
      use: { viewport: { width: 768, height: 1024 } },
    },
    {
      name: "responsive-mobile",
      testMatch: "**/responsive.spec.ts",
      use: { viewport: { width: 390, height: 844 } },
    },
  ],
});

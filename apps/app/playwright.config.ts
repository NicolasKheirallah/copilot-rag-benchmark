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
  },
  projects: [
    {
      name: "desktop",
      testIgnore: ["**/responsive.spec.ts", "**/csp.spec.ts"],
      // Existing audit flows inject axe through a script tag; keep that bypass
      // isolated here rather than applying it to every browser test.
      use: { bypassCSP: true },
    },
    {
      name: "responsive-tablet",
      testMatch: "**/responsive.spec.ts",
      use: { viewport: { width: 768, height: 1024 }, bypassCSP: true },
    },
    {
      name: "responsive-mobile",
      testMatch: "**/responsive.spec.ts",
      use: { viewport: { width: 390, height: 844 }, bypassCSP: true },
    },
    {
      // Production build served with the engine's real CSP headers. No audit
      // script injection is isolated into this project: it must pass as served.
      name: "production-csp",
      testMatch: "**/csp.spec.ts",
      use: { bypassCSP: false },
    },
  ],
});

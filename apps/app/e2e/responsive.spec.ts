import { createRequire } from "node:module";
import { expect, test, type Page } from "@playwright/test";

const require = createRequire(import.meta.url);
const axePath = require.resolve("axe-core/axe.min.js");
const token = process.env.COPILOT_E2E_TOKEN ?? "playwright-local-session-token";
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
  "color-contrast",
];

async function login(page: Page): Promise<void> {
  await page.goto(`/?token=${token}`, { waitUntil: "domcontentloaded" });
  await expect(page.getByRole("heading", { level: 1, name: "Overview" })).toBeVisible();
  await expect(page).not.toHaveURL(/token=/);
}

async function responsiveAxeSmoke(page: Page, label: string): Promise<void> {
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
  expect(violations, `${label} responsive accessibility violations: ${JSON.stringify(violations, null, 2)}`).toEqual([]);
}

async function expectNoDocumentOverflow(page: Page): Promise<void> {
  const metrics = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  expect(metrics.scrollWidth, `document overflow: ${JSON.stringify(metrics)}`).toBeLessThanOrEqual(metrics.clientWidth + 1);
}

test("Overview/tablet and mobile viewports have no overflow or color-contrast/axe violations", async ({ page }, testInfo) => {
  await page.setViewportSize(testInfo.project.use.viewport ?? { width: 390, height: 844 });
  await login(page);
  await expectNoDocumentOverflow(page);
  const nav = page.getByRole("navigation", { name: "Primary navigation" });
  await expect(nav).toBeVisible();
  await expect(page.getByRole("main")).toBeVisible();
  // The Compare action is intentionally disabled until overview data resolves;
  // Fluent's disabled style is excluded from WCAG contrast, so wait for the
  // loaded state rather than auditing a transient disabled button.
  await expect(page.getByRole("button", { name: "Compare" })).toBeEnabled();
  await responsiveAxeSmoke(page, `Overview ${testInfo.project.name}`);

  await page.getByRole("link", { name: "Settings", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Settings" })).toBeVisible();
  await expectNoDocumentOverflow(page);
  await responsiveAxeSmoke(page, `Settings ${testInfo.project.name}`);
});

test("skip link is the first tab stop, targets main, and primary navigation precedes main in reading order", async ({ page }, testInfo) => {
  await page.setViewportSize(testInfo.project.use.viewport ?? { width: 390, height: 844 });
  await login(page);
  await page.keyboard.press("Tab");
  const skip = page.getByRole("link", { name: "Skip to main content" });
  await expect(skip).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#main-content")).toBeFocused();
  const readingOrder = await page.evaluate(() => {
    const nav = document.querySelector('nav[aria-label="Primary navigation"]');
    const main = document.querySelector("main#main-content");
    if (!nav || !main) return false;
    return Boolean(nav.compareDocumentPosition(main) & Node.DOCUMENT_POSITION_FOLLOWING);
  });
  expect(readingOrder).toBe(true);
});

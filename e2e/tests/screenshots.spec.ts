import { mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { expect, test, type Page } from "@playwright/test";

import { PERSONAS, startDemo, switchPersona } from "./helpers";

/**
 * Captures the real screenshots used by the README, docs and landing page preview.
 * Run: npx playwright test --project=screenshots
 */
const here = dirname(fileURLToPath(import.meta.url));
const DOCS = resolve(here, "../../docs/screenshots");
const PREVIEW = resolve(here, "../../frontend/public/preview");
mkdirSync(DOCS, { recursive: true });
mkdirSync(PREVIEW, { recursive: true });

test.describe.configure({ mode: "serial" });

async function settle(page: Page) {
  await page.waitForLoadState("networkidle");
  await expect(page.locator("main [role=status]:not([data-toast-region])")).toHaveCount(0); // skeletons, spinners
  await expect(page.locator(".animate-pulse, .animate-spin")).toHaveCount(0);
  await page.evaluate(() => document.fonts.ready);
  // Toasts are transient; keep them out of documentation images.
  await page.locator("[data-toast-region]").evaluateAll((els) => els.forEach((el) => ((el as HTMLElement).style.visibility = "hidden")));
}

async function shot(page: Page, name: string, ...extra: string[]) {
  await settle(page);
  await page.screenshot({ path: `${DOCS}/${name}.png` });
  for (const path of extra) await page.screenshot({ path });
  await page.locator("[data-toast-region]").evaluateAll((els) => els.forEach((el) => ((el as HTMLElement).style.visibility = "")));
}

test("desktop screens", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await startDemo(page);
  await switchPersona(page, PERSONAS.hse);

  await page.goto("/app");
  await expect(page.getByRole("heading", { name: /Overview/ })).toBeVisible();
  await shot(page, "overview-desktop", `${PREVIEW}/overview-desktop.png`);

  await page.goto("/app/hazards");
  await expect(page.getByRole("table")).toBeVisible();
  await shot(page, "hazard-register-desktop");

  // A rated hazard with corrective actions shows the full workflow.
  await page.getByRole("row").filter({ hasText: /Action required|Ready for closure/ }).filter({ hasText: /High|Critical/ }).getByRole("link").first().click();
  await expect(page.getByText(/Risk assessment/).first()).toBeVisible();
  await shot(page, "hazard-detail-desktop");

  await page.goto("/app/actions?view=submitted");
  await page.getByRole("table").getByRole("link").first().click();
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await shot(page, "action-detail-desktop");

  await page.goto("/app/inspections");
  await page.getByRole("row").filter({ hasText: /Submitted|Reviewed/ }).getByRole("link").first().click();
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await shot(page, "inspection-desktop");

  await page.goto("/app/reports");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await shot(page, "reports-desktop");
});

test("phone screens", async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const page = await context.newPage();
  await startDemo(page); // starts as the HSE coordinator
  await page.goto("/app/actions");
  await shot(page, "actions-phone");

  await switchPersona(page, PERSONAS.worker);
  await page.goto("/app/hazards/new");
  await page.getByRole("main").getByLabel(/What did you see/).fill("Unguarded floor opening near stair 2");
  await page.getByRole("main").getByLabel(/^Category/).selectOption({ index: 1 });
  await page.getByRole("main").getByLabel(/Describe the problem/).fill("Plywood cover moved aside, opening about 1 m wide, no barricade.");
  await page.getByRole("main").getByLabel(/What did you see/).blur();
  await settle(page);
  await page.screenshot({ path: `${PREVIEW}/report-phone.png`, scale: "css" });
  await shot(page, "report-hazard-phone");

  await page.goto("/app");
  await shot(page, "worker-home-phone");
  await context.close();
});

test("landing page", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto("/");
  await expect(page.getByTestId("start-demo").first()).toBeVisible();
  await shot(page, "landing-desktop");
  await page.screenshot({ path: `${DOCS}/landing-desktop-full.png`, fullPage: true });
});

test("landing page on a phone", async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 375, height: 812 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const page = await context.newPage();
  await page.goto("/");
  await expect(page.getByTestId("start-demo").first()).toBeVisible();
  await settle(page);
  await page.screenshot({ path: `${DOCS}/landing-mobile.png`, fullPage: true, scale: "css" });
  await context.close();
});

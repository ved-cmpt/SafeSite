import { expect, test } from "@playwright/test";

import { PERSONAS, expectAccessible, startDemo, switchPersona } from "./helpers";

test("landing page has no serious accessibility violations", async ({ page }) => {
  await page.goto("/");
  await expectAccessible(page, "landing");
});

test("core app pages have no serious accessibility violations", async ({ page }) => {
  test.setTimeout(120_000); // scans 16 page states; leave room when the suite runs in parallel
  await startDemo(page);
  const pages = ["/app", "/app/hazards", "/app/hazards/new", "/app/incidents", "/app/inspections", "/app/actions", "/app/reports", "/app/research", "/app/findings", "/app/notifications", "/app/templates", "/app/documents", "/app/sites"];
  for (const path of pages) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.waitForLoadState("networkidle");
    await expectAccessible(page, path);
  }
  // Detail pages and an open dialog.
  await page.goto("/app/hazards");
  await page.getByRole("row").filter({ hasText: /Under review|Action required/ }).getByRole("link", { name: /HAZ-/ }).first().click();
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await page.waitForLoadState("networkidle");
  await expectAccessible(page, "hazard detail");
  await page.getByRole("button", { name: "Rate risk" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expectAccessible(page, "risk rating dialog with matrix");
  await page.keyboard.press("Escape");
  await page.goto("/app/inspections?status=");
  await page.getByRole("link", { name: /INS-/ }).first().click();
  await page.waitForLoadState("networkidle");
  await expectAccessible(page, "inspection detail");

  await switchPersona(page, PERSONAS.admin);
  for (const [list, name] of [
    ["/app/actions?view=submitted", "action detail"],
    ["/app/incidents?status=", "incident detail"],
  ] as const) {
    await page.goto(list);
    await page.getByRole("table").getByRole("link").first().click();
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.waitForLoadState("networkidle");
    await expectAccessible(page, name);
  }
  await page.goto("/app/users");
  await page.waitForLoadState("networkidle");
  await expectAccessible(page, "people");
});

test("phone layout has no serious accessibility violations", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 740 });
  await startDemo(page);
  await page.waitForLoadState("networkidle");
  await expectAccessible(page, "phone overview");
  await page.goto("/app/hazards/new");
  await expectAccessible(page, "phone report form");
  await page.goto("/app/research");
  await expect(page.getByTestId("research-headline")).toBeVisible();
  await expectAccessible(page, "phone research");
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow, "horizontal overflow on phone research").toBeLessThanOrEqual(0);
});

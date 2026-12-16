import { expect, test } from "@playwright/test";

import { PERSONAS, expectToast, startDemo, switchPersona, uniqueTitle } from "./helpers";

test.use({ viewport: { width: 375, height: 740 }, isMobile: true, hasTouch: true });

test("a worker reports a hazard on a phone from the bottom bar", async ({ page }) => {
  await startDemo(page);
  await switchPersona(page, PERSONAS.worker);
  await page.getByRole("link", { name: "Report a hazard" }).click();
  await page.getByRole("main").getByLabel("What did you see?").fill(uniqueTitle("Trailing cable across stair"));
  await page.getByRole("main").getByLabel("Category").selectOption("struck_by");
  await expect(page.getByRole("main").getByLabel(/^Site/)).toHaveValue(/.+/); // single site is preselected
  await page.getByRole("main").getByLabel("Describe the problem").fill("Extension lead runs across the stair landing at ankle height.");
  await page.getByRole("button", { name: "Submit report" }).click();
  await expectToast(page, /reported/);
  // No horizontal scrolling on the detail page.
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
});

test("lists render as cards and the drawer exposes navigation on a phone", async ({ page }) => {
  await startDemo(page);
  await page.getByRole("link", { name: "Hazards" }).last().click();
  await expect(page.getByRole("table")).toBeHidden();
  await expect(page.getByRole("list", { name: "Hazards" }).getByRole("link").first()).toBeVisible();
  await page.getByRole("button", { name: "More" }).click();
  await expect(page.getByRole("dialog", { name: "Menu" }).getByRole("link", { name: "Inspections" })).toBeVisible();
  for (const width of [375, 768]) {
    await page.setViewportSize({ width, height: 800 });
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    expect(overflow, `horizontal overflow at ${width}px`).toBeLessThanOrEqual(0);
  }
});

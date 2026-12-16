import { readFile } from "node:fs/promises";

import { expect, test } from "@playwright/test";

import { startDemo, uniqueTitle } from "./helpers";

test("dashboard reflects a new hazard, drills through to overdue actions and exports them", async ({ page }) => {
  await startDemo(page); // HSE coordinator

  const openHazards = page.getByRole("link", { name: /Open hazards/ });
  const before = Number((await openHazards.locator("p").nth(1).textContent())?.trim());
  expect(before).toBeGreaterThan(0);

  // A newly submitted hazard shows up in the backlog figure.
  await page.goto("/app/hazards/new");
  const main = page.getByRole("main");
  await main.getByLabel(/What did you see/).fill(uniqueTitle("Loose handrail on stair"));
  await main.getByLabel(/^Site/).selectOption({ label: "Riverstone Office Build" });
  await main.getByLabel(/^Category/).selectOption({ label: "Fall" });
  await main.getByLabel(/Describe the problem/).fill("Handrail bracket pulled out of the wall on level 2.");
  await main.getByRole("button", { name: "Submit report" }).click();
  await expect(page).toHaveURL(/\/app\/hazards\/[0-9a-f-]{36}$/);
  await page.goto("/app");
  await expect(openHazards).toContainText(String(before + 1));

  // Drill-through: the overdue card opens the matching filtered list.
  const overdueCard = page.getByRole("link", { name: /Overdue actions/ });
  const overdue = Number((await overdueCard.locator("p").nth(1).textContent())?.trim());
  await overdueCard.click();
  await expect(page).toHaveURL(/\/app\/actions\?view=overdue/);
  await expect(page.getByRole("button", { name: "Overdue", pressed: true })).toBeVisible();
  await expect(page.getByText(new RegExp(`^${overdue} actions?$`))).toBeVisible();

  // Export carries the synthetic-data label, filters and a row count; cells are injection-safe.
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: "Export CSV" }).click()]);
  expect(download.suggestedFilename()).toMatch(/^safesite-actions-\d{4}-\d{2}-\d{2}\.csv$/);
  const csv = await readFile((await download.path())!, "utf8");
  expect(csv).toContain("SYNTHETIC DEMO DATA");
  expect(csv).toMatch(/Filters,.*overdue/);
  expect(csv).toContain(`Rows,${overdue} of ${overdue}`);
  expect(csv).not.toMatch(/(^|,)[=+@]/m);
});

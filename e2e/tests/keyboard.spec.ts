import { expect, test } from "@playwright/test";

import { startDemo } from "./helpers";

test("the demo can be started and used with the keyboard only", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  await page.getByTestId("start-demo").first().focus();
  await page.keyboard.press("Enter");
  await page.waitForURL("**/app");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible(); // the app shell loads on demand

  // "/" focuses global search; arrows and Enter open a result.
  await page.locator("body").click({ position: { x: 5, y: 400 } });
  await page.keyboard.press("/");
  const search = page.getByRole("combobox", { name: /Search records/ });
  await expect(search).toBeFocused();
  await search.fill("HAZ-000");
  await expect(page.getByRole("listbox", { name: "Search results" }).getByRole("option").first()).toBeVisible();
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/app\/hazards\/[0-9a-f-]+$/);

  // Persona menu opens from the keyboard and Escape closes it, returning focus.
  const switcher = page.getByTestId("persona-switcher").filter({ visible: true });
  await switcher.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("menu")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("menu")).toBeHidden();
  await expect(switcher).toBeFocused();
});

test("dialogs trap focus and close with Escape", async ({ page }) => {
  await startDemo(page);
  await page.goto("/app/hazards?status=under_review");
  await page.getByRole("link", { name: /HAZ-/ }).first().click();
  await page.getByRole("button", { name: "Rate risk" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  for (let i = 0; i < 40; i++) await page.keyboard.press("Tab");
  expect(await dialog.evaluate((d) => d.contains(document.activeElement))).toBe(true);
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
});

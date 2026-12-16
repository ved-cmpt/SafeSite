import { expect, test } from "@playwright/test";

import { PERSONAS, expectToast, startDemo, switchPersona } from "./helpers";

/** Spec journey 2: inspection failure → linked action → verification → inspection closure. */
test("failed inspection item gets a verified action before the inspection closes", async ({ page }) => {
  await startDemo(page);
  await switchPersona(page, PERSONAS.supervisor);
  await page.getByRole("link", { name: "Inspections" }).first().click();
  await page.getByRole("button", { name: "Schedule" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Site").selectOption({ label: "Riverstone Office Build" });
  await dialog.getByLabel("Template").selectOption({ index: 1 });
  await dialog.getByLabel("Area").fill("Level 4 scaffold, north face");
  await dialog.getByRole("button", { name: "Schedule" }).click();
  await expectToast(page, /scheduled/);
  await expect(page.getByText(/template v\d/)).toBeVisible();

  await page.getByRole("button", { name: "Start", exact: true }).click();
  await expectToast(page, "Inspection started");

  const groups = page.getByRole("group").filter({ has: page.getByRole("button", { name: "Pass" }) });
  const count = await groups.count();
  expect(count).toBeGreaterThan(2);

  // First item fails; a note is required.
  await groups.nth(0).getByRole("button", { name: "Fail" }).click();
  await page.getByRole("button", { name: "Save failure" }).click();
  await expect(page.getByText(/note|at least/i).first()).toBeVisible();
  await page.getByRole("main").getByLabel("What's wrong").fill("Missing mid-rail on two bays");
  await page.getByRole("button", { name: "Save failure" }).click();
  await expect(page.getByText("“Missing mid-rail on two bays”")).toBeVisible();

  // Everything else passes.
  for (let i = 1; i < count; i++) {
    await groups.nth(i).getByRole("button", { name: "Pass" }).click();
    await expect(groups.nth(i).getByRole("button", { name: "Pass" })).toHaveAttribute("aria-pressed", "true");
  }
  await page.getByRole("button", { name: "Submit", exact: true }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Submit" }).click();
  await expectToast(page, /submitted/);
  const inspectionUrl = page.url();

  // The failure is not disposed yet, so review is blocked.
  await switchPersona(page, PERSONAS.hse);
  await page.goto(inspectionUrl);
  await page.getByRole("button", { name: "Mark reviewed" }).click();
  await expectToast(page, /action, a linked hazard or an HSE disposition|undisposed|disposition/i);

  // Link a corrective action to the finding, then review succeeds.
  await page.getByRole("button", { name: "Action", exact: true }).click();
  const actionDialog = page.getByRole("dialog");
  await actionDialog.getByLabel("What needs to be done").fill("Fit mid-rails on bays 3 and 4");
  await actionDialog.getByLabel("Owner").selectOption({ label: "Elena Sorensen · Supervisor" });
  await actionDialog.getByLabel("Control type").selectOption("engineering");
  await actionDialog.getByRole("button", { name: "Assign action" }).click();
  await expectToast(page, /assigned/);
  await page.getByRole("button", { name: "Mark reviewed" }).click();
  await expectToast(page, "Inspection reviewed");
  await expect(page.getByText("Reviewed", { exact: true }).first()).toBeVisible();

  // Closure waits for the linked action.
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await expectToast(page, /not verified yet/);

  // The supervisor who owns the action completes it...
  await page.getByRole("link", { name: /Fit mid-rails on bays 3 and 4/ }).click();
  const actionUrl = page.url();
  await switchPersona(page, PERSONAS.supervisor);
  await page.goto(actionUrl);
  await page.getByRole("button", { name: "Start work" }).click();
  await expectToast(page, "Action started");
  await page.getByRole("button", { name: "Submit for verification" }).click();
  await page.getByRole("dialog").getByLabel("What was done").fill("Mid-rails fitted on bays 3 and 4; scaffold tag updated.");
  await page.getByRole("dialog").getByRole("button", { name: "Submit for verification" }).click();
  await expectToast(page, /sent for verification/);

  // ...an HSE coordinator verifies it, and the inspection can close.
  await switchPersona(page, PERSONAS.hse);
  await page.goto(actionUrl);
  await page.getByRole("button", { name: "Verify" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Verify" }).click();
  await expectToast(page, /verified/);
  await page.goto(inspectionUrl);
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await expectToast(page, /closed/);
  await expect(page.getByText("Closed", { exact: true }).first()).toBeVisible();
});

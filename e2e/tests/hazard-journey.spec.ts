import { expect, test } from "@playwright/test";

import { PERSONAS, expectToast, startDemo, switchPersona, uniqueTitle } from "./helpers";

/** Spec journey 1: hazard report → risk → action → independent verification → closure. */
test("hazard goes from report to verified closure with an audit trail", async ({ page }) => {
  const title = uniqueTitle("Unguarded edge at loading bay");
  await startDemo(page);

  // Worker reports from the report form.
  await switchPersona(page, PERSONAS.worker);
  await page.getByRole("link", { name: "Report hazard" }).first().click();
  await page.getByRole("main").getByLabel("What did you see?").fill(title);
  await page.getByRole("main").getByLabel(/^Site/).selectOption({ label: "Riverstone Office Build" });
  await page.getByRole("main").getByLabel("Category").selectOption("fall");
  await page.getByRole("main").getByLabel("Describe the problem").fill("Guard rail removed for a delivery and not put back; two-metre drop.");
  await page.getByRole("main").getByLabel("What was done right away").fill("Cones placed and area taped off.");
  await page.getByRole("button", { name: "Submit report" }).click();
  await expectToast(page, /reported/);
  const hazardUrl = page.url();
  await expect(page.getByRole("heading", { level: 1, name: title })).toBeVisible();
  await expect(page.getByText("Submitted", { exact: true }).first()).toBeVisible();

  // Supervisor reviews, rates and assigns an action back to the worker.
  await switchPersona(page, PERSONAS.supervisor);
  await page.goto(hazardUrl);
  await page.getByRole("button", { name: "Start review" }).click();
  await expectToast(page, "Review started");
  await page.getByRole("button", { name: "Rate risk" }).click();
  await page.getByRole("button", { name: /Likelihood 3 Possible, severity 3 Moderate/ }).click();
  await page.getByRole("dialog").getByLabel("Control type").selectOption("engineering");
  await page.getByRole("dialog").getByLabel("Rationale").fill("Regular foot traffic near the edge during deliveries.");
  await page.getByRole("button", { name: "Save rating" }).click();
  await expectToast(page, "Risk rating saved");
  await expect(page.getByText("Moderate").first()).toBeVisible();

  await page.getByRole("button", { name: "Require action" }).click();
  await expectToast(page, /action required/i);
  await page.getByRole("button", { name: "Add action" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("What needs to be done").fill("Reinstate the guard rail and add a toe board");
  await dialog.getByLabel("Owner").selectOption({ label: "Jamie Okafor · Worker" });
  await dialog.getByLabel("Control type").selectOption("engineering");
  await dialog.getByRole("button", { name: "Assign action" }).click();
  await expectToast(page, /assigned to Jamie Okafor/);
  // Closure is blocked while the action is unresolved.
  await page.getByRole("button", { name: "Ready for closure" }).click();
  await expectToast(page, /not verified yet/);

  // Worker completes the action.
  await switchPersona(page, PERSONAS.worker);
  await page.goto(hazardUrl);
  await page.getByRole("link", { name: /Reinstate the guard rail/ }).click();
  await page.getByRole("button", { name: "Start work" }).click();
  await expectToast(page, "Action started");
  await page.getByRole("button", { name: "Submit for verification" }).click();
  await page.getByRole("dialog").getByLabel("What was done").fill("Guard rail bolted back and toe board fitted; checked by foreman.");
  await page.getByRole("dialog").getByRole("button", { name: "Submit for verification" }).click();
  await expectToast(page, /sent for verification/);
  const actionUrl = page.url();

  // HSE verifies independently.
  await switchPersona(page, PERSONAS.hse);
  await page.goto(actionUrl);
  await page.getByRole("button", { name: "Verify" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Verify" }).click();
  await expectToast(page, /verified/);

  // Supervisor requests closure; HSE closes.
  await switchPersona(page, PERSONAS.supervisor);
  await page.goto(hazardUrl);
  await page.getByRole("button", { name: "Ready for closure" }).click();
  await expectToast(page, "Ready for HSE closure");
  await expect(page.getByRole("button", { name: "Close" })).toHaveCount(0);

  await switchPersona(page, PERSONAS.hse);
  await page.goto(hazardUrl);
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Close", exact: true }).last().click();
  await expectToast(page, /closed/);
  await expect(page.getByText("Closed", { exact: true }).first()).toBeVisible();

  // History shows the whole chain.
  const history = page.getByRole("list", { name: /Audit history/ });
  for (const step of ["Reported", "Start review", "Risk rated", "Require action", "Action added", "Ready for closure", "Closed"]) {
    await expect(history.getByText(step, { exact: true }).first()).toBeVisible();
  }
});

test("the person who completed an action cannot verify it", async ({ page }) => {
  await startDemo(page);
  // Seeded edge case: an action owned and completed by HSE advisor Marcus Hale.
  await switchPersona(page, PERSONAS.hse2);
  await page.goto("/app/actions?status=submitted");
  await page.getByRole("row", { name: /Paint pedestrian walkway/ }).getByRole("link").click();
  await expect(page.getByRole("button", { name: "Verify" })).toHaveCount(0);
  await expect(page.getByRole("note")).toContainText(/another HSE coordinator must verify/);
});

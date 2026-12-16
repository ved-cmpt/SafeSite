import { expect, test } from "@playwright/test";

import { PERSONAS, expectToast, startDemo, switchPersona, uniqueTitle } from "./helpers";

/** Spec journey 3: near miss → investigation → no-action decision by HSE → closure. */
test("near miss is investigated and closed with a no-action rationale", async ({ page }) => {
  const title = uniqueTitle("Pallet slipped from forklift forks");
  await startDemo(page);
  await switchPersona(page, PERSONAS.worker);
  await page.goto("/app/incidents/new");
  await page.getByRole("main").getByLabel("Type").selectOption("near_miss");
  await page.getByRole("main").getByLabel("Short title").fill(title);
  await page.getByRole("main").getByLabel(/^Site/).selectOption({ label: "Riverstone Office Build" });
  await page.getByRole("main").getByLabel("What happened").fill("Pallet slid off the forks while turning; nobody was in the aisle.");
  await page.getByRole("button", { name: "Submit report" }).click();
  await expectToast(page, /reported/);
  const url = page.url();

  await switchPersona(page, PERSONAS.supervisor);
  await page.goto(url);
  await page.getByRole("button", { name: "Start review" }).click();
  await expectToast(page, "Review started");
  await page.getByRole("button", { name: "Start investigation" }).click();
  await expectToast(page, "Investigation started");
  await page.getByRole("button", { name: "Edit" }).click();
  await page.getByRole("dialog").getByLabel("Investigation summary").fill("Load was not wrapped and the operator turned at speed on a slope.");
  await page.getByRole("button", { name: "Save" }).click();
  await expectToast(page, "Investigation saved");
  // Supervisors cannot decide that no action is needed.
  await expect(page.getByRole("button", { name: "No action required" })).toHaveCount(0);

  await switchPersona(page, PERSONAS.hse);
  await page.goto(url);
  await page.getByRole("button", { name: "No action required" }).click();
  await page.getByRole("dialog").getByLabel(/no corrective action/i).fill("Short");
  await page.getByRole("dialog").getByRole("button", { name: "No action required" }).click();
  await expect(page.getByRole("dialog").getByText(/at least 20/i)).toBeVisible();
  await page.getByRole("dialog").getByLabel(/no corrective action/i).fill("Already covered by the site-wide load wrapping toolbox talk last week.");
  await page.getByRole("dialog").getByRole("button", { name: "No action required" }).click();
  await expectToast(page, /without actions/);
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Close", exact: true }).last().click();
  await expectToast(page, /closed/);
  await expect(page.getByText(/No corrective action required/)).toBeVisible();
});

/** Spec journey 3, action path: incident → investigation → action → verified closure. */
test("incident is investigated, fixed by an action and closed after verification", async ({ page }) => {
  const title = uniqueTitle("Hand cut from unguarded grinder");
  await startDemo(page);
  await switchPersona(page, PERSONAS.worker);
  await page.goto("/app/incidents/new");
  await page.getByRole("main").getByLabel("Type").selectOption("injury_illness");
  await page.getByRole("main").getByLabel("Short title").fill(title);
  await page.getByRole("main").getByLabel(/^Site/).selectOption({ label: "Riverstone Office Build" });
  await page.getByRole("main").getByLabel("What happened").fill("Grinder guard was missing; minor cut to the left hand, first aid given.");
  await page.getByRole("button", { name: "Submit report" }).click();
  await expectToast(page, /reported/);
  const url = page.url();

  await switchPersona(page, PERSONAS.supervisor);
  await page.goto(url);
  await page.getByRole("button", { name: "Start review" }).click();
  await expectToast(page, "Review started");
  await page.getByRole("button", { name: "Start investigation" }).click();
  await expectToast(page, "Investigation started");
  await page.getByRole("button", { name: "Edit" }).click();
  await page.getByRole("dialog").getByLabel("Investigation summary").fill("Guard removed to fit a larger disc; no pre-use check was done.");
  await page.getByRole("button", { name: "Save" }).click();
  await expectToast(page, "Investigation saved");
  await page.getByRole("button", { name: "Add action" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("What needs to be done").fill("Refit grinder guard and add a pre-use tool check");
  await dialog.getByLabel("Owner").selectOption({ label: "Elena Sorensen · Supervisor" });
  await dialog.getByLabel("Control type").selectOption("engineering");
  await dialog.getByRole("button", { name: "Assign action" }).click();
  await expectToast(page, /assigned/);
  await page.getByRole("button", { name: "Require action" }).click();
  await expectToast(page, /action required/i);

  await page.getByRole("link", { name: /Refit grinder guard/ }).click();
  const actionUrl = page.url();
  await page.getByRole("button", { name: "Start work" }).click();
  await expectToast(page, "Action started");
  await page.getByRole("button", { name: "Submit for verification" }).click();
  await page.getByRole("dialog").getByLabel("What was done").fill("Guard refitted; pre-use check added to the daily tool sheet.");
  await page.getByRole("dialog").getByRole("button", { name: "Submit for verification" }).click();
  await expectToast(page, /sent for verification/);

  await switchPersona(page, PERSONAS.hse);
  await page.goto(actionUrl);
  await page.getByRole("button", { name: "Verify" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Verify" }).click();
  await expectToast(page, /verified/);

  await page.goto(url);
  await page.getByRole("button", { name: "Send to verification" }).click();
  await expectToast(page, "Sent to HSE for verification");
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Close", exact: true }).last().click();
  await expectToast(page, /closed/);
  await expect(page.getByText("Closed", { exact: true }).first()).toBeVisible();
});

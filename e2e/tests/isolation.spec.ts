import { expect, test } from "@playwright/test";

import { PERSONAS, expectToast, startDemo, switchPersona, uniqueTitle } from "./helpers";

/** Two visitors get separate workspaces: records never leak between sessions. */
test("records created in one browser session are invisible to another", async ({ browser }) => {
  const first = await browser.newContext();
  const second = await browser.newContext();
  const a = await first.newPage();
  const b = await second.newPage();
  const marker = uniqueTitle("Isolation marker");

  await startDemo(a);
  await switchPersona(a, PERSONAS.supervisor);
  await a.goto("/app/hazards/new");
  await a.getByRole("main").getByLabel("What did you see?").fill(marker);
  await a.getByRole("main").getByLabel(/^Site/).selectOption({ label: "Riverstone Office Build" });
  await a.getByRole("main").getByLabel("Category").selectOption("other");
  await a.getByRole("main").getByLabel("Describe the problem").fill("Only visible to the first visitor's workspace.");
  await a.getByRole("button", { name: "Submit report" }).click();
  await expectToast(a, /reported/);
  const privateUrl = new URL(a.url()).pathname;

  await startDemo(b);
  await b.goto(privateUrl);
  await expect(b.getByRole("heading", { name: "Page not found" })).toBeVisible();
  await b.goto("/app/hazards?status=");
  await expect(b.getByText(marker)).toHaveCount(0);
  await b.getByRole("combobox", { name: /Search records/ }).fill(marker.slice(0, 16));
  await expect(b.getByText("No matching records you can see.")).toBeVisible();

  // The first visitor still sees it.
  await a.goto(privateUrl);
  await expect(a.getByRole("heading", { level: 1, name: marker })).toBeVisible();
  await first.close();
  await second.close();
});

import { expect, test, type Page } from "@playwright/test";

import { PERSONAS, expectAccessible, expectToast, startDemo, switchPersona } from "./helpers";

/** The guide panel's own "Switch to …" button, so persona changes follow the tour. */
async function guideSwitch(page: Page, name: string) {
  const guide = page.getByRole("region", { name: /Analyze trends|Review an inspection/ });
  await guide.getByRole("button", { name: `Switch to ${name}` }).click();
  await expectToast(page, `Now viewing as ${name}`);
  await expect(guide.getByText(`Viewing as ${name}`)).toBeVisible();
}

async function guideNext(page: Page) {
  await page.getByRole("region", { name: /Analyze trends|Review an inspection/ }).getByRole("button", { name: "Next" }).click();
}

test("a chart segment opens exactly the records it counts, with the same filters", async ({ page }) => {
  await startDemo(page);
  const chart = page.getByRole("region", { name: "Hazards by category" });
  await chart.getByRole("button", { name: /Table view of Hazards by category/ }).click();
  const firstRow = chart.getByRole("row").nth(1);
  const category = (await firstRow.getByRole("rowheader").textContent())!.trim();
  const count = Number((await firstRow.getByRole("cell").first().textContent())!.trim());
  expect(count).toBeGreaterThan(0);
  await firstRow.getByRole("link", { name: category }).click();
  await expect(page).toHaveURL(/\/app\/hazards\?.*status=reported.*from=.*to=.*category=/);
  await expect(page.getByRole("note").filter({ hasText: "as counted on the overview" })).toBeVisible();
  await expect(page.getByText(`${count} ${count === 1 ? "hazard" : "hazards"}`, { exact: true })).toBeVisible();
  await expect(page.getByRole("table").getByRole("link", { name: /HAZ-/ })).toHaveCount(Math.min(count, 25));

  // The same holds for the risk chart's unassessed bucket: never shown as low.
  await page.goto("/app");
  const risk = page.getByRole("region", { name: "Risk distribution" });
  await risk.getByRole("button", { name: /Table view/ }).click();
  const unassessedRow = risk.getByRole("row", { name: /Unassessed/ });
  const unassessed = Number((await unassessedRow.getByRole("cell").first().textContent())!.trim());
  await unassessedRow.getByRole("link", { name: "Unassessed" }).click();
  await expect(page).toHaveURL(/risk_band=unassessed/);
  await expect(page.getByText(`${unassessed} ${unassessed === 1 ? "hazard" : "hazards"}`, { exact: true })).toBeVisible();
});

test("analyze trends: research answer, saved finding and reopened evidence", async ({ page }) => {
  await startDemo(page);
  await page.getByRole("button", { name: /Analyze trends/ }).click();
  const guide = page.getByRole("region", { name: "Analyze trends" });
  await expect(guide.getByText("1/5")).toBeVisible();
  await expect(guide.getByText(`Viewing as ${PERSONAS.hse}`)).toBeVisible();
  await guideNext(page);
  await guideNext(page);
  await guide.getByRole("link", { name: "Open Research" }).click();

  await expect(page.getByRole("heading", { name: "Research", level: 1 })).toBeVisible();
  const headline = page.getByTestId("research-headline");
  await expect(headline).toContainText("Occupational disease or illness");
  await expect(page.getByText(/93 of 137/).first()).toBeVisible();
  await expect(page.getByRole("region", { name: "Source" })).toContainText("Open Government Licence");
  await expect(page.getByRole("region", { name: "Data quality" })).toContainText("Matches");
  await page.waitForLoadState("networkidle");
  await expectAccessible(page, "research");

  // A filter change updates the answer from the server.
  await page.getByRole("group", { name: "Periods" }).getByLabel("2024").click();
  await expect(page.getByText(/55 of 75/).first()).toBeVisible();
  await expect(page).toHaveURL(/periods=2022%2C2023|periods=2022,2023/);

  // The earlier series cannot be mixed with the overviews; changes there are shown as counts.
  await page.getByRole("group", { name: "Series" }).getByRole("button").first().click();
  await expect(headline).toContainText("131 of 254");
  await expect(page.getByText(/\+65\.2%/)).toBeVisible();

  await page.getByRole("button", { name: "Save as finding" }).click();
  await expectToast(page, /Saved FND-\d{4} as a proposed review/);
  await expect(page.getByTestId("finding-share")).toHaveText("131 of 254 (51.6%)");
  await expect(page.getByText("Public research")).toBeVisible();
  await page.waitForLoadState("networkidle");
  await expectAccessible(page, "finding detail");

  await page.getByRole("link", { name: "Reopen evidence" }).click();
  await expect(page).toHaveURL(/\/app\/research\?dataset=.*periods=2006/);
  await expect(page.getByTestId("research-headline")).toContainText("131 of 254");

  await page.goto("/app/findings");
  await expect(page.getByRole("table").getByText("131 of 254 (51.6%)", { exact: true })).toBeVisible();
  await expectAccessible(page, "findings list");
});

test("review an inspection: return, fix and independent verification through the guide", async ({ page }) => {
  test.setTimeout(120_000);
  await startDemo(page);
  await page.getByRole("button", { name: /Review an inspection/ }).click();
  await expect(page.getByText("INS-0008").first()).toBeVisible();
  const trail = page.getByTestId("finding-trail");
  await expect(trail).toContainText("Secure and mark the floor opening cover");
  await expect(trail.getByText("Open", { exact: true }).first()).toBeVisible();
  const inspectionUrl = page.url();

  await guideSwitch(page, PERSONAS.supervisor);
  await guideNext(page);
  await guideSwitch(page, PERSONAS.worker);
  await page.getByRole("region", { name: "Review an inspection" }).getByRole("link", { name: "Open the action" }).click();
  await page.getByRole("button", { name: "Start work" }).click();
  await expectToast(page, "Action started");
  await page.getByRole("button", { name: "Submit for verification" }).click();
  await page.getByRole("dialog").getByLabel("What was done").fill("Cover screwed down at grid E4.");
  await page.getByRole("dialog").getByLabel("Evidence reference").fill("Photo E4-1");
  await page.getByRole("dialog").getByRole("button", { name: "Submit for verification" }).click();
  await expectToast(page, /sent for verification/);
  await expect(page.getByRole("button", { name: "Verify" })).toHaveCount(0); // the owner cannot verify

  await guideNext(page);
  await guideSwitch(page, PERSONAS.hse2);
  await page.getByRole("region", { name: "Review an inspection" }).getByRole("link", { name: "Open the action" }).click();
  await page.getByRole("button", { name: "Reject" }).click();
  await page.getByRole("dialog").getByLabel("What still needs doing").fill("Cover is fixed but not marked as a hole.");
  await page.getByRole("dialog").getByRole("button", { name: "Reject" }).click();
  await expectToast(page, "Sent back to the owner");

  // The owner fixes it; a different HSE coordinator verifies.
  const actionUrl = page.url();
  await switchPersona(page, PERSONAS.worker);
  await page.goto(actionUrl);
  await page.getByRole("button", { name: "Submit for verification" }).click();
  await page.getByRole("dialog").getByLabel("What was done").fill("Cover fixed and marked 'Hole - do not remove'.");
  await page.getByRole("dialog").getByLabel("Evidence reference").fill("Photo E4-2");
  await page.getByRole("dialog").getByRole("button", { name: "Submit for verification" }).click();
  await expectToast(page, /sent for verification/);
  await switchPersona(page, PERSONAS.hse2);
  await page.goto(actionUrl);
  await page.getByRole("button", { name: "Verify" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Verify" }).click();
  await expectToast(page, /verified/);

  await guideNext(page);
  await guideSwitch(page, PERSONAS.hse);
  await page.goto(inspectionUrl);
  await expect(trail.getByText("Verified", { exact: true }).first()).toBeVisible();
  await expect(trail.getByText("Returned 1×")).toBeVisible();
  await expect(trail).toContainText("Cover is fixed but not marked as a hole.");
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await expectToast(page, /closed/);
  await page.waitForLoadState("networkidle");
  await expectAccessible(page, "inspection with finding trail");

  await guideNext(page);
  await page.getByRole("region", { name: "Review an inspection" }).getByRole("link", { name: "Open INS-0007" }).click();
  await expect(page.getByTestId("finding-trail")).toContainText("Returned 1×");
});

test("research and findings are hidden from workers", async ({ page }) => {
  await startDemo(page);
  await switchPersona(page, PERSONAS.worker);
  await expect(page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Research" })).toHaveCount(0);
  const res = await page.request.get("/api/v1/research/summary");
  expect(res.status()).toBe(403);
});

test("the landing page opens a guided path directly", async ({ page }) => {
  await page.goto("/");
  await page.getByTestId("tour-inspection").click();
  await page.waitForURL(/\/app(\?.*)?$/);
  const guide = page.getByRole("region", { name: "Review an inspection" });
  await expect(guide.getByText("1/5")).toBeVisible();
  await expect(guide.getByRole("link", { name: "Open INS-0008" })).toBeVisible();
  await expect(page).not.toHaveURL(/tour=/);
});

test("research downloads follow the current selection", async ({ page }) => {
  await startDemo(page);
  await page.goto("/app/research?periods=2022,2023");
  await expect(page.getByTestId("research-headline")).toContainText("55 of 75");
  const group = page.getByRole("group", { name: "Download this selection" });
  await expect(group.getByRole("link", { name: /Excel workbook/ })).toHaveAttribute("href", /periods=2022%2C2023/);
  for (const [name, file] of [
    [/Excel workbook/, "SafeSite_Analysis.xlsx"],
    [/Word report/, "SafeSite_Findings.docx"],
    [/PDF report/, "SafeSite_Findings.pdf"],
  ] as const) {
    const download = page.waitForEvent("download");
    await group.getByRole("link", { name }).click();
    const file1 = await download;
    expect(file1.suggestedFilename()).toBe(file);
    expect((await file1.failure()) ?? "").toBe("");
  }
  // An explicitly empty selection reaches the server as empty, not as the default.
  for (const label of ["Motor vehicle incident", "Workplace incident", "Occupational disease or illness"]) {
    const box = page.getByRole("group", { name: "Type of fatality" }).getByLabel(label);
    await box.click();
    await expect(box).not.toBeChecked(); // wait for the server's selection before the next click
  }
  await expect(page.getByTestId("research-headline")).toContainText("No recorded values");
  await expect(group.getByRole("link", { name: /Excel workbook/ })).toHaveAttribute("href", /categories=(&|$)/);
});

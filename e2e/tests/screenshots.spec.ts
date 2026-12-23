import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { expect, test, type Browser, type Locator, type Page } from "@playwright/test";
import sharp from "sharp";

import { PERSONAS, startDemo, switchPersona } from "./helpers";

/**
 * Captures the real screenshots used by the README, the docs and the landing page.
 * Run: npx playwright test --project=screenshots
 *
 * Landing images are captured at 2x from the seeded demo, encoded as AVIF and WebP (plus a
 * half-size variant for large images) and listed with their pixel sizes in shots.json, so
 * the page can reserve their space before they load.
 */
const here = dirname(fileURLToPath(import.meta.url));
const DOCS = resolve(here, "../../docs/screenshots");
const LANDING = resolve(here, "../../frontend/public/landing");
const MANIFEST = resolve(here, "../../frontend/src/pages/landing/shots.json");
mkdirSync(DOCS, { recursive: true });
mkdirSync(LANDING, { recursive: true });

test.describe.configure({ mode: "serial" });

async function settle(page: Page) {
  await page.waitForLoadState("networkidle");
  await expect(page.locator("main [role=status]:not([data-toast-region])")).toHaveCount(0); // skeletons, spinners
  await expect(page.locator(".animate-pulse, .animate-spin")).toHaveCount(0);
  await page.evaluate(() => document.fonts.ready);
  // Toasts are transient; keep them out of documentation images.
  await page.locator("[data-toast-region]").evaluateAll((els) => els.forEach((el) => ((el as HTMLElement).style.visibility = "hidden")));
}

async function shot(page: Page, name: string) {
  await settle(page);
  await page.screenshot({ path: `${DOCS}/${name}.png` });
  await page.locator("[data-toast-region]").evaluateAll((els) => els.forEach((el) => ((el as HTMLElement).style.visibility = "")));
}

// ---- Landing page assets -------------------------------------------------------------

type Box = { x: number; y: number; width: number; height: number };
type Mark = { x: number; y: number; w: number; h: number };
type ShotEntry = { width: number; height: number; half: boolean; marks?: Record<string, Mark> };

const manifest: Record<string, ShotEntry> = existsSync(MANIFEST) ? JSON.parse(readFileSync(MANIFEST, "utf8")) : {};

/** Encode a 2x PNG capture as AVIF + WebP; large images also get a half-size pair. */
async function encode(name: string, png: Buffer, marks?: Record<string, Mark>) {
  const { width = 0, height = 0 } = await sharp(png).metadata();
  const half = width >= 1600;
  const variants: [string, number][] = [[name, width]];
  if (half) variants.push([`${name}-half`, Math.round(width / 2)]);
  for (const [file, w] of variants) {
    const img = sharp(png).resize({ width: w });
    await img.clone().avif({ quality: 64, effort: 6, chromaSubsampling: "4:4:4" }).toFile(`${LANDING}/${file}.avif`);
    await img.clone().webp({ quality: 86, effort: 6, smartSubsample: true }).toFile(`${LANDING}/${file}.webp`);
  }
  manifest[name] = { width, height, half, ...(marks ? { marks } : {}) };
  const sorted = Object.fromEntries(Object.entries(manifest).sort(([a], [b]) => a.localeCompare(b)));
  writeFileSync(MANIFEST, JSON.stringify(sorted, null, 2) + "\n");
}

/**
 * Capture a region, computed after the page settles. Boxes are viewport coordinates, so the
 * viewport must be tall enough for the region.
 */
async function capture(page: Page, name: string, region: () => Promise<Box>, marks?: Record<string, Locator>) {
  await settle(page);
  await page.evaluate(() => window.scrollTo(0, 0));
  let box = await region();
  const view = page.viewportSize()!;
  if (box.y + box.height > view.height) {
    // Bring the region just below the fixed top bar (56 px on phones), then measure again.
    await page.evaluate((dy) => window.scrollBy(0, dy), box.y - 72);
    await page.waitForTimeout(100);
    box = await region();
  }
  expect(box.y + box.height, `${name} must fit in the viewport`).toBeLessThanOrEqual(view.height);
  const png = await page.screenshot({ clip: box, animations: "disabled", caret: "hide" });
  let rel: Record<string, Mark> | undefined;
  if (marks) {
    rel = {};
    for (const [key, loc] of Object.entries(marks)) {
      const m = (await loc.boundingBox())!;
      const pct = (v: number) => Math.round(v * 10000) / 100;
      rel[key] = { x: pct((m.x - box.x) / box.width), y: pct((m.y - box.y) / box.height), w: pct(m.width / box.width), h: pct(m.height / box.height) };
    }
  }
  await page.locator("[data-toast-region]").evaluateAll((els) => els.forEach((el) => ((el as HTMLElement).style.visibility = "")));
  await encode(name, png, rel);
}

const viewportBox = (page: Page) => async (): Promise<Box> => ({ x: 0, y: 0, ...page.viewportSize()! });

/** A region of the main content area: full width, from `top` (CSS px below main's top) for `height` px. */
const mainRegion = (page: Page, top: number, height: number) => async (): Promise<Box> => {
  const main = (await page.locator("main").boundingBox())!;
  return { x: main.x, y: main.y + top, width: main.width, height };
};

/** The box around several elements, with padding. */
const around =
  (pad: number, ...locs: Locator[]) =>
  async (): Promise<Box> => {
    const boxes = await Promise.all(locs.map(async (l) => (await l.boundingBox())!));
    const x = Math.min(...boxes.map((b) => b.x)) - pad;
    const y = Math.min(...boxes.map((b) => b.y)) - pad;
    const r = Math.max(...boxes.map((b) => b.x + b.width)) + pad;
    const btm = Math.max(...boxes.map((b) => b.y + b.height)) + pad;
    return { x, y, width: r - x, height: btm - y };
  };

async function hiDpiPage(browser: Browser, width: number, height: number, phone = false) {
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: 2, isMobile: phone, hasTouch: phone });
  return { context, page: await context.newPage() };
}

function card(page: Page, heading: string | RegExp) {
  return page.locator("section").filter({ has: page.getByRole("heading", { name: heading, exact: typeof heading === "string" }) }).first();
}

test("desktop screens", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await startDemo(page);
  await switchPersona(page, PERSONAS.hse);

  await page.goto("/app");
  await expect(page.getByRole("heading", { name: /Overview/ })).toBeVisible();
  await shot(page, "overview-desktop");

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

test("analysis screens", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await startDemo(page);
  await switchPersona(page, PERSONAS.hse);

  await page.goto("/app/research");
  await expect(page.getByTestId("research-headline")).toContainText("93 of 137");
  await shot(page, "research-desktop");

  await page.getByRole("button", { name: "Save as finding" }).click();
  await expect(page).toHaveURL(/\/app\/findings\/[0-9a-f-]+$/);
  await expect(page.getByTestId("finding-share")).toBeVisible();
  await shot(page, "finding-desktop");

  // The guided inspection example: a failed item through action, return and verification.
  const me = await (await page.request.get("/api/v1/me")).json();
  await page.goto(`/app/inspections/${me.walkthrough.example_inspection_id}`);
  await expect(page.getByTestId("finding-trail")).toBeVisible();
  await page.getByTestId("finding-trail").scrollIntoViewIfNeeded();
  await shot(page, "inspection-trail-desktop");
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
  await shot(page, "report-hazard-phone");

  await page.goto("/app");
  await shot(page, "worker-home-phone");
  await context.close();
});

test("landing assets: dashboard, features and step crops", async ({ browser }) => {
  test.setTimeout(180_000);
  const { context, page } = await hiDpiPage(browser, 1440, 900);
  await startDemo(page); // starts as the HSE coordinator
  await switchPersona(page, PERSONAS.hse);

  // Hero: the whole overview screen, as a visitor would first see it.
  await page.goto("/app");
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
  await capture(page, "hero-dashboard", viewportBox(page));

  // Spotlight: KPI cards down to the by-site table, with the three KPI cards marked.
  const stat = (name: string) => page.locator("main .rounded-lg.p-4").filter({ hasText: name });
  const bySite = page.locator('[aria-labelledby="by-site"]');
  await page.setViewportSize({ width: 1440, height: 1400 });
  await capture(page, "spotlight-dashboard", around(16, stat("Open hazards"), bySite), {
    open: stat("Open hazards"),
    overdue: stat("Overdue actions"),
    closure: stat("Verified closure rate"),
  });
  await capture(page, "step-learn", around(0, card(page, "Hazards by category")));

  await page.setViewportSize({ width: 1280, height: 800 });

  // Feature 1: the hazard register.
  await page.goto("/app/hazards");
  await expect(page.getByRole("table")).toBeVisible();
  await capture(page, "feature-register", mainRegion(page, 0, 650));

  // Feature 2 + step 2: the risk matrix, with a cell chosen.
  await page.getByRole("row").filter({ hasText: /Under review/ }).filter({ hasText: /Moderate/ }).getByRole("link", { name: /HAZ-/ }).first().click();
  await page.waitForURL(/\/app\/hazards\/[0-9a-f-]{36}$/);
  await page.getByRole("button", { name: "Rate risk" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  await dialog.getByRole("button", { name: /^Likelihood 4 .*severity 4 / }).click();
  await page.waitForTimeout(150);
  // The dialog itself, from its title down to the score preview under the matrix.
  await capture(page, "feature-risk", async () => {
    const d = (await dialog.boundingBox())!;
    return { x: d.x, y: d.y, width: d.width, height: Math.min(d.height, Math.round(d.width / 1.5)) };
  });
  await capture(page, "step-assess", around(6, dialog.getByRole("table", { name: /risk matrix/ })));
  await page.keyboard.press("Escape");

  // A hazard with two corrective actions, for the "Act" step (captured at phone width below).
  await page.goto("/app/hazards");
  const withActions = page.getByRole("row").filter({ hasText: /Action required/ }).filter({ has: page.getByRole("cell", { name: "2", exact: true }) }).getByRole("link", { name: /HAZ-/ }).first();
  const hazardRef = (await withActions.textContent())!.trim();

  // Feature 3: an inspection whose failed items create actions.
  await page.goto("/app/inspections");
  await page.getByRole("row").filter({ hasText: /Submitted/ }).getByRole("link").first().click();
  await page.waitForURL(/\/app\/inspections\/[0-9a-f-]{36}$/);
  await capture(page, "feature-inspection", mainRegion(page, 0, 650));

  // Feature 4 + step 4: an action awaiting independent verification, with its history.
  await page.goto("/app/actions?view=submitted");
  await page.getByRole("table").getByRole("link").first().click();
  await page.waitForURL(/\/app\/actions\/[0-9a-f-]{36}$/);
  await expect(page.getByRole("list", { name: /Audit history/ })).toBeVisible();
  await capture(page, "feature-verify", mainRegion(page, 0, 650));
  await context.close();

  // Narrow captures read better at landing-page sizes.
  const narrow = await hiDpiPage(browser, 640, 900);
  await startDemo(narrow.page);
  await narrow.page.goto("/app/actions?view=submitted");
  await narrow.page.getByRole("main").getByRole("link", { name: /ACT-/ }).first().click();
  await narrow.page.waitForURL(/\/app\/actions\/[0-9a-f-]{36}$/);
  await capture(narrow.page, "solution-action", around(16, narrow.page.locator("main .ref-id").filter({ visible: true }).first(), card(narrow.page, "Details")));
  await narrow.context.close();

  // Phone width: the step crops (they read better narrow) and the hero phone.
  const phone = await hiDpiPage(browser, 390, 844, true);
  await startDemo(phone.page); // HSE coordinator
  await phone.page.goto("/app/hazards");
  await phone.page.getByRole("main").getByRole("link", { name: new RegExp(hazardRef) }).first().click();
  await phone.page.waitForURL(/\/app\/hazards\/[0-9a-f-]{36}$/);
  await capture(phone.page, "step-act", around(0, card(phone.page, /Corrective actions/)));

  await phone.page.goto("/app/actions?view=submitted");
  await phone.page.getByRole("main").getByRole("link", { name: /ACT-/ }).first().click();
  await phone.page.waitForURL(/\/app\/actions\/[0-9a-f-]{36}$/);
  await capture(phone.page, "step-verify", around(12, phone.page.locator("main .ref-id").filter({ visible: true }).first(), phone.page.getByRole("group", { name: "Record actions" })));

  await switchPersona(phone.page, PERSONAS.worker);
  await phone.page.goto("/app/hazards/new");
  const pf = phone.page.getByRole("main");
  await pf.getByLabel(/What did you see/).fill("Unguarded floor opening near stair 2");
  await pf.getByLabel(/^Category/).selectOption({ index: 1 });
  await pf.getByLabel(/What did you see/).blur();
  await capture(phone.page, "step-report", around(12, phone.page.locator('label[for="title"]'), phone.page.locator("#category")));
  await pf.getByLabel(/Describe the problem/).fill("Plywood cover moved aside, opening about 1 m wide, no barricade.");
  await pf.getByLabel(/What did you see/).blur();
  await capture(phone.page, "hero-phone", viewportBox(phone.page));
  await phone.context.close();
});

/** Scroll through the landing page so every lazy image loads, then return to the top. */
async function loadLanding(page: Page) {
  await page.goto("/");
  await expect(page.getByTestId("start-demo").first()).toBeVisible();
  const height = await page.evaluate(() => document.body.scrollHeight);
  for (let y = 0; y < height; y += 500) await page.evaluate((v) => window.scrollTo(0, v), y);
  await page.waitForLoadState("networkidle");
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.waitForTimeout(200); // the nav returns to its transparent state
  await page.evaluate(() => document.fonts.ready);
}

test("landing page", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await loadLanding(page);
  await page.screenshot({ path: `${DOCS}/landing-desktop.png` });
  await page.screenshot({ path: `${DOCS}/landing-desktop-full.png`, fullPage: true });
});

test("landing page on a phone", async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 375, height: 812 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const page = await context.newPage();
  await loadLanding(page);
  await page.screenshot({ path: `${DOCS}/landing-mobile.png`, fullPage: true, scale: "css" });
  await context.close();
});

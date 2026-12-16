import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";

export const PERSONAS = {
  worker: "Jamie Okafor",
  supervisor: "Elena Sorensen",
  hse: "Priya Raman",
  hse2: "Marcus Hale",
  admin: "Dana Whitlock",
} as const;

/** Start a fresh, isolated demo workspace from the landing page. */
export async function startDemo(page: Page) {
  await page.goto("/");
  await page.getByTestId("start-demo").first().click();
  await page.waitForURL("**/app");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
}

/** Switch demo persona through the sidebar profile menu (desktop) or the drawer (phone). */
export async function switchPersona(page: Page, name: string) {
  const viewport = page.viewportSize();
  if (viewport && viewport.width < 768) {
    await page.getByRole("button", { name: "More" }).click();
  }
  const switcher = page.getByTestId("persona-switcher").filter({ visible: true });
  if ((await switcher.textContent())?.includes(name)) {
    if (viewport && viewport.width < 768) await page.keyboard.press("Escape");
    return; // already this persona
  }
  await switcher.click();
  await page.getByRole("menuitem", { name: new RegExp(name) }).click();
  await expectToast(page, `Now viewing as ${name}`);
}

export async function expectToast(page: Page, text: string | RegExp) {
  await expect(page.getByRole("status").filter({ hasText: text }).first()).toBeVisible();
}

/** Zero serious or critical axe violations (WCAG 2.x A/AA rules). */
export async function expectAccessible(page: Page, label: string) {
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  const bad = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  const summary = bad.map((v) => `${v.id} (${v.impact}): ${v.nodes.slice(0, 3).map((n) => n.target.join(" ")).join(", ")}`);
  expect(summary, `axe violations on ${label}`).toEqual([]);
}

export function uniqueTitle(prefix: string) {
  return `${prefix} ${Date.now().toString(36).slice(-5)}`;
}

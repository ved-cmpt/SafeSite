import { expect, test, type Page } from "@playwright/test";

import { expectAccessible } from "./helpers";

/** Scroll through the page so lazy images load, then return to the top. */
async function loadAllImages(page: Page) {
  const height = await page.evaluate(() => document.body.scrollHeight);
  for (let y = 0; y < height; y += 600) {
    await page.evaluate((v) => window.scrollTo(0, v), y);
  }
  await page.waitForLoadState("networkidle");
  await page.evaluate(() => window.scrollTo(0, 0));
}

test.describe("landing page", () => {
  test("nav links jump to their sections and the bar turns solid on scroll", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await page.goto("/");
    const header = page.getByRole("banner");
    const background = () => header.evaluate((el) => getComputedStyle(el).backgroundColor);
    expect(await background()).toBe("rgba(0, 0, 0, 0)");

    const nav = page.getByRole("navigation", { name: "Main" });
    for (const [link, heading] of [
      ["Product", "One record, from first report to verified fix."],
      ["How it works", "From report to verified closure in five steps."],
      ["Roles", "Four roles, each with a clear job."],
      ["FAQ", "Questions, answered plainly."],
    ] as const) {
      await nav.getByRole("link", { name: link, exact: true }).click();
      await expect(page.getByRole("heading", { level: 2, name: heading })).toBeInViewport();
    }
    await expect(page).toHaveURL(/#faq$/);
    expect(await background()).toBe("rgb(15, 27, 45)");
    await expect(page.getByRole("link", { name: "GitHub" }).first()).toHaveAttribute("href", "https://github.com/ved-cmpt/SafeSite");
  });

  test("the phone menu is a focus-trapped drawer that closes with Escape and on navigation", async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 740 });
    await page.goto("/");
    await expect(page.getByRole("navigation", { name: "Main" })).toBeHidden();

    const menu = page.getByRole("button", { name: "Open menu" });
    await menu.click();
    const drawer = page.getByRole("dialog", { name: "Menu" });
    await expect(drawer).toBeVisible();
    // While the drawer is open the rest of the page is hidden from assistive technology.
    await expect(page.getByRole("button", { name: "Open menu", includeHidden: true })).toHaveAttribute("aria-expanded", "true");
    await expectAccessible(page, "landing drawer");

    // Focus stays inside the drawer.
    for (let i = 0; i < 8; i++) {
      await page.keyboard.press("Tab");
      expect(await drawer.evaluate((el) => el.contains(document.activeElement))).toBe(true);
    }
    await page.keyboard.press("Escape");
    await expect(drawer).toBeHidden();
    await expect(menu).toBeFocused();

    // Choosing a section closes the drawer and moves focus there.
    await menu.click();
    await drawer.getByRole("link", { name: "How it works" }).click();
    await expect(drawer).toBeHidden();
    await expect(page.locator("#how-it-works")).toBeFocused();
    await expect(page.getByRole("heading", { level: 2, name: /five steps/ })).toBeInViewport();
    await expect(page).toHaveURL(/#how-it-works$/);
  });

  test("FAQ answers open and close by mouse and keyboard", async ({ page }) => {
    await page.goto("/");
    const faq = page.locator("#faq");
    const questions = faq.getByRole("button");
    await expect(questions).toHaveCount(8);

    const q = faq.getByRole("button", { name: "Is this a compliance or emergency system?" });
    const answer = faq.getByRole("region", { name: "Is this a compliance or emergency system?" });
    await expect(q).toHaveAttribute("aria-expanded", "false");
    await expect(answer).toBeHidden();
    await q.click();
    await expect(q).toHaveAttribute("aria-expanded", "true");
    await expect(answer).toContainText("doesn’t monitor or respond to emergencies");
    await q.click();
    await expect(answer).toBeHidden();

    const first = questions.first();
    await first.focus();
    await page.keyboard.press("Enter");
    await expect(first).toHaveAttribute("aria-expanded", "true");
    await page.keyboard.press("Space");
    await expect(first).toHaveAttribute("aria-expanded", "false");

    await q.click();
    await expectAccessible(page, "landing with an FAQ answer open");
  });

  test("Try the demo in the hero opens a demo workspace, and the page then offers to continue", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("main").getByTestId("start-demo").first().click();
    await page.waitForURL("**/app");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.goto("/");
    await expect(page.getByRole("main").getByRole("link", { name: "Continue your demo" }).first()).toHaveAttribute("href", "/app");
    await expect(page.getByRole("banner").getByRole("link", { name: "Open workspace" })).toBeVisible();
  });

  for (const width of [375, 768, 1280, 1440]) {
    test(`layout holds at ${width} px: no overflow, images load, the phone never covers the dashboard`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      await page.goto("/");
      await loadAllImages(page);

      expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBe(0);

      const images = await page.locator("main img").evaluateAll((imgs) =>
        (imgs as HTMLImageElement[])
          .filter((img) => img.checkVisibility())
          .map((img) => ({
            src: img.currentSrc,
            ok: img.complete && img.naturalWidth > 0,
            contained: getComputedStyle(img).objectFit === "contain",
            ratio: img.width / img.height,
            natural: img.naturalWidth / img.naturalHeight,
          })),
      );
      expect(images.length).toBeGreaterThanOrEqual(12);
      for (const img of images) {
        expect(img.ok, `${img.src} loaded`).toBe(true);
        if (!img.contained) expect(Math.abs(img.ratio - img.natural), `${img.src} keeps its aspect ratio`).toBeLessThan(0.02);
      }

      const frame = (await page.getByRole("img", { name: /SafeSite overview/ }).boundingBox())!;
      expect(frame.x).toBeGreaterThanOrEqual(0);
      expect(frame.x + frame.width).toBeLessThanOrEqual(width);
      const phone = page.getByRole("img", { name: /Reporting a hazard on a phone/ });
      if (width >= 640) {
        const p = (await phone.boundingBox())!;
        // The screenshot's own page gutter is 24 of its 1440 px; the phone (with its 6 px bezel)
        // may overlap only that.
        const gutter = (24 / 1440) * frame.width;
        expect(frame.x + frame.width - (p.x - 6)).toBeLessThanOrEqual(gutter + 1);
      } else {
        await expect(phone).toBeHidden();
      }

      await expectAccessible(page, `landing at ${width} px`);
    });
  }
});

import { defineConfig, devices } from "@playwright/test";

/**
 * Runs against a live SafeSite instance (API + built SPA on one origin).
 * Locally: `uvicorn` on :8000 with STATIC_DIR pointing at frontend/dist, or `docker compose up`.
 */
const baseURL = process.env.E2E_BASE_URL ?? "http://localhost:8000";

export default defineConfig({
  testDir: "./tests",
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: true,
  workers: process.env.CI ? 2 : 4,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : [["list"]],
  use: { baseURL, trace: "retain-on-failure", screenshot: "only-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 900 } }, testIgnore: /screenshots\.spec/ },
    { name: "screenshots", testMatch: /screenshots\.spec/, use: { ...devices["Desktop Chrome"] } },
  ],
});

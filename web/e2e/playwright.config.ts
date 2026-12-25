import { defineConfig, devices } from "@playwright/test";

/**
 * MedAssist Playwright config for story-level acceptance evidence.
 * - Trace, video and screenshots are recorded for every test so each AC can be replayed.
 * - slowMo (default 250 ms) lets you follow the clicks in headed mode; set PW_SLOWMO=0 for fast runs.
 * - PW_HTML_DIR moves the HTML report, e.g. ../docs/agile/evidence/MA-002/playwright-report
 *
 * NOTE: this replaces the repo's existing web/playwright.config.ts. It keeps that file's
 * globalSetup (resets the demo customer wallet) and webServer (starts `pnpm dev` if needed).
 */
const baseURL =
  process.env.E2E_BASE_URL || process.env.PLAYWRIGHT_BASE_URL || "http://localhost:3000";

export default defineConfig({
  testDir: "./e2e",
  globalSetup: "./e2e/global-setup.ts",
  timeout: 60_000,
  workers: 1,
  fullyParallel: false,
  reporter: [
    ["html", { open: "never", outputFolder: process.env.PW_HTML_DIR || "playwright-report" }],
    ["list"],
  ],
  use: {
    ...devices["Desktop Chrome"],
    baseURL,
    trace: "on",
    video: "on",
    screenshot: "on",
    launchOptions: { slowMo: Number(process.env.PW_SLOWMO ?? 250) },
  },
  webServer: {
    command: "pnpm dev",
    url: baseURL,
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },
});

import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { loginAs } from "../fixtures/auth";

/**
 * MA-009 — Inter and JetBrains Mono fonts really load.
 * Story: docs/agile/stories/MA-009.md
 */

const EVIDENCE_DIR = path.resolve(__dirname, "../../../docs/agile/evidence/MA-009");

function evidencePath(name: string): string {
  fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
  return path.join(EVIDENCE_DIR, name);
}

test.describe("MA-009 fonts", () => {
  test("[MA-009][AC-2] Google Fonts CSS and woff2 files are requested and return 200", async ({ page }) => {
    const cssResponses: { url: string; status: number }[] = [];
    const woff2Responses: { url: string; status: number }[] = [];
    page.on("response", (res) => {
      const url = res.url();
      if (url.startsWith("https://fonts.googleapis.com/css2")) {
        cssResponses.push({ url, status: res.status() });
      } else if (url.startsWith("https://fonts.gstatic.com/") && url.includes(".woff2")) {
        woff2Responses.push({ url, status: res.status() });
      }
    });

    await page.goto("/login");
    await page.evaluate(() => document.fonts.ready);
    await expect.poll(() => woff2Responses.length, { timeout: 15_000 }).toBeGreaterThan(0);

    const fontCss = cssResponses.find(
      (r) => r.url.includes("family=Inter") && r.url.includes("family=JetBrains+Mono"),
    );
    expect(fontCss, "Google Fonts css2 request for Inter + JetBrains Mono").toBeTruthy();
    expect(fontCss!.status).toBe(200);
    expect(woff2Responses.some((r) => r.status === 200)).toBe(true);

    await page.screenshot({ path: evidencePath("ac2-login.png"), fullPage: true });
  });

  test("[MA-009][AC-3] Inter is the body font and is loaded", async ({ page }) => {
    await page.goto("/login");
    const result = await page.evaluate(async () => {
      await document.fonts.ready;
      return {
        bodyFamily: getComputedStyle(document.body).fontFamily,
        faces: [...document.fonts].map((f) => ({
          family: f.family.replace(/^["']|["']$/g, ""),
          status: f.status,
        })),
      };
    });
    expect(result.bodyFamily.startsWith("Inter")).toBe(true);
    expect(result.faces.some((f) => f.family === "Inter" && f.status === "loaded")).toBe(true);
  });

  test("[MA-009][AC-4] JetBrains Mono is used on /shop SKU lines and is loaded", async ({ page }) => {
    await loginAs(page, "customer");
    await expect(page).toHaveURL(/\/shop/);

    const mono = page.locator(".font-mono:visible").first();
    await expect(mono).toBeVisible({ timeout: 15_000 });

    const result = await page.evaluate(async () => {
      await document.fonts.ready;
      const el = [...document.querySelectorAll<HTMLElement>(".font-mono")].find(
        (e) => e.offsetParent !== null,
      )!;
      return {
        family: getComputedStyle(el).fontFamily,
        faces: [...document.fonts].map((f) => ({
          family: f.family.replace(/^["']|["']$/g, ""),
          status: f.status,
        })),
      };
    });
    expect(result.family.replace(/^["']/, "").startsWith("JetBrains Mono")).toBe(true);
    expect(result.faces.some((f) => f.family === "JetBrains Mono" && f.status === "loaded")).toBe(true);

    await mono.scrollIntoViewIfNeeded();
    await page.screenshot({ path: evidencePath("ac4-mono.png") });
  });
});

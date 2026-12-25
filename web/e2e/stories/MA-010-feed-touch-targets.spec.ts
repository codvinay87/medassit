import fs from "node:fs";
import path from "node:path";
import { expect, test, type Page, type Response } from "@playwright/test";
import { loginAs } from "../fixtures/auth";

/**
 * MA-010 — /feed tabs and Save buttons meet the 48 px touch target.
 * Story: docs/agile/stories/MA-010.md
 * Precondition: run `cd backend && .venv/bin/python -m pytest tests/test_feed.py -q` to seed a feed item.
 */

const EVIDENCE_DIR = path.resolve(__dirname, "../../../docs/agile/evidence/MA-010");

function evidencePath(name: string): string {
  fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
  return path.join(EVIDENCE_DIR, name);
}

const isFeedGet = (tab: string) => (r: Response) =>
  r.request().method() === "GET" && r.url().includes(`/api/v1/feed?tab=${tab}`);

/** Logs in, then opens /feed through the in-app "Area feed" link (sessions are in memory). */
async function openFeed(page: Page): Promise<{ items: { item_id: string }[] }> {
  await loginAs(page, "customer");
  await expect(page).toHaveURL(/\/shop/);
  const first = page.waitForResponse(isFeedGet("trending"));
  await page.getByRole("link", { name: /feed/i }).first().click();
  await expect(page).toHaveURL(/\/feed/);
  const res = await first;
  expect(res.status()).toBe(200);
  return res.json();
}

async function requireItems(data: { items: unknown[] }) {
  expect(data.items.length, "Seed feed items first: run tests/test_feed.py").toBeGreaterThan(0);
}

async function expectTouchSize(loc: ReturnType<Page["locator"]>) {
  const box = await loc.boundingBox();
  expect(box, "element is visible").not.toBeNull();
  expect(box!.height).toBeGreaterThanOrEqual(48);
  expect(box!.width).toBeGreaterThanOrEqual(48);
}

test.describe("MA-010 feed touch targets", () => {
  test("[MA-010][AC-1] tabs are at least 48 px and each click loads its feed", async ({ page }) => {
    await openFeed(page);
    for (const tab of ["trending", "new", "saved"]) {
      const btn = page.getByTestId(`feed-tab-${tab}`);
      await expectTouchSize(btn);
      // trending is already active, so re-click may be served from cache; wait only for other tabs.
      if (tab === "trending") {
        await btn.click();
        continue;
      }
      const [res] = await Promise.all([page.waitForResponse(isFeedGet(tab)), btn.click()]);
      expect(res.status()).toBe(200);
    }
    await page.getByTestId("feed-tab-trending").scrollIntoViewIfNeeded();
    await page.screenshot({ path: evidencePath("ac1-tabs.png") });
  });

  test("[MA-010][AC-2] Save buttons are at least 48x48 px", async ({ page }) => {
    await requireItems(await openFeed(page));
    const buttons = page.getByTestId("feed-save-btn");
    await expect(buttons.first()).toBeVisible();
    const count = await buttons.count();
    expect(count).toBeGreaterThan(0);
    for (let i = 0; i < count; i++) await expectTouchSize(buttons.nth(i));
    await page.screenshot({ path: evidencePath("ac2-save-buttons.png") });
  });

  test("[MA-010][AC-3] size holds after saving and save/unsave work", async ({ page }) => {
    const data = await openFeed(page);
    await requireItems(data);
    const itemId = data.items[0].item_id;
    const btn = page.getByTestId("feed-save-btn").first();
    await expect(btn).toBeVisible();

    // Make sure the item starts unsaved (a previous run may have left it saved).
    if ((await btn.getAttribute("aria-label")) === "Remove saved post") {
      await btn.click();
      await expect(btn).toHaveAttribute("aria-label", "Save post");
    }

    const [saveRes] = await Promise.all([
      page.waitForResponse(
        (r) => r.request().method() === "POST" && r.url().includes(`/api/v1/feed/items/${itemId}/save`),
      ),
      btn.click(),
    ]);
    expect(saveRes.status()).toBe(200);
    await expect(btn).toHaveText("Saved");
    await expect(btn).toHaveAttribute("aria-label", "Remove saved post");
    await expectTouchSize(btn);

    const [savedRes] = await Promise.all([
      page.waitForResponse(isFeedGet("saved")),
      page.getByTestId("feed-tab-saved").click(),
    ]);
    const saved = await savedRes.json();
    expect(saved.items.some((i: { item_id: string }) => i.item_id === itemId)).toBe(true);

    await page.getByTestId("feed-tab-trending").click();
    const btn2 = page.getByTestId("feed-save-btn").first();
    await expect(btn2).toHaveAttribute("aria-label", "Remove saved post");
    const [delRes] = await Promise.all([
      page.waitForResponse(
        (r) => r.request().method() === "DELETE" && r.url().includes(`/api/v1/feed/items/${itemId}/save`),
      ),
      btn2.click(),
    ]);
    expect(delRes.status()).toBe(200);
    await expect(btn2).toHaveAttribute("aria-label", "Save post");
  });

  test("[MA-010][AC-4] tablist semantics and Save accessible name", async ({ page }) => {
    await requireItems(await openFeed(page));
    const lists = page.locator('[role="tablist"]');
    await expect(lists).toHaveCount(1);
    await expect(lists).toHaveAttribute("aria-label", "Feed filter");
    const tabs = lists.locator('[role="tab"]');
    await expect(tabs).toHaveCount(3);
    await expect(lists.locator('[role="tab"][aria-selected="true"]')).toHaveCount(1);
    await expect(page.getByTestId("feed-tab-trending")).toHaveAttribute("aria-selected", "true");

    await page.getByTestId("feed-tab-new").click();
    await expect(page.getByTestId("feed-tab-new")).toHaveAttribute("aria-selected", "true");
    await expect(lists.locator('[role="tab"][aria-selected="true"]')).toHaveCount(1);

    await page.getByTestId("feed-tab-trending").click();
    await expect(page.getByRole("button", { name: "Save post" }).first()).toBeVisible();
  });
});

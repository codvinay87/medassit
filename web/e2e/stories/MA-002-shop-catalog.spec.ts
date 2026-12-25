import fs from "node:fs";
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { loginAs, rupeesTextToPaise } from "../fixtures/auth";

/**
 * MA-002 — Customer /shop shows all 30 seeded medicines, 8 life-saving badges, wallet order.
 * Story: docs/agile/stories/MA-002.md
 *
 * Expected test ids the implementation adds (see the story):
 *   medicine-card      one per catalog item, with data-sku and data-price-paise
 *   life-saving-badge  inside a life-saving card
 *   add-to-cart        inside a card
 * Existing ids: wallet-balance, place-order, order-placed.
 *
 */

const EVIDENCE_DIR = path.resolve(__dirname, "../../../docs/agile/evidence/MA-002");

function evidencePath(name: string): string {
  fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
  return path.join(EVIDENCE_DIR, name);
}

/**
 * Collects console errors and 5xx responses for the "zero errors" check.
 * (QA round 1: Chrome logged a 404 for /favicon.ico when no app icon existed — fixed via web/src/app/favicon.ico.)
 */
function watchErrors(page: Page) {
  const consoleErrors: string[] = [];
  const serverErrors: string[] = [];
  page.on("console", (msg) => {
    if (msg.type() === "error") consoleErrors.push(msg.text());
  });
  page.on("pageerror", (err) => consoleErrors.push(err.message));
  page.on("response", (res) => {
    if (res.status() >= 500) serverErrors.push(res.status() + " " + res.url());
  });
  return { consoleErrors, serverErrors };
}

test.describe("MA-002 shop catalog", () => {
  test("[MA-002][AC-1] shop lists all 30 seeded medicines with 8 life-saving badges", async ({ page }) => {
    const errors = watchErrors(page);

    const catalogResponse = page.waitForResponse(
      (res) => res.url().includes("/api/v1/catalog") && res.request().method() === "GET",
      { timeout: 20_000 },
    );
    await loginAs(page, "customer");
    await expect(page).toHaveURL(/\/shop/, { timeout: 15_000 });

    const res = await catalogResponse;
    expect(res.ok(), "GET /api/v1/catalog should succeed").toBeTruthy();
    const body = (await res.json()) as { items: Array<{ sku: string; is_life_saving: boolean }> };
    expect(body.items.length, "seed has 30 medicines").toBe(30);

    const cards = page.getByTestId("medicine-card");
    await expect(cards).toHaveCount(30, { timeout: 15_000 });

    // Cards come from the API, not hardcoded: every API SKU appears exactly once.
    const renderedSkus = await cards.evaluateAll((els) => els.map((el) => el.getAttribute("data-sku")));
    expect(new Set(renderedSkus).size).toBe(30);
    for (const item of body.items) expect(renderedSkus).toContain(item.sku);

    const expectedLifeSaving = body.items.filter((i) => i.is_life_saving).length;
    expect(expectedLifeSaving, "seed has 8 life-saving medicines").toBe(8);
    await expect(page.getByTestId("life-saving-badge")).toHaveCount(8);

    await page.screenshot({ path: evidencePath("ac1-shop.png"), fullPage: true });

    expect(errors.serverErrors, "no 5xx responses").toEqual([]);
    expect(errors.consoleErrors, "no console errors").toEqual([]);
  });

  test("[MA-002][AC-2] wallet order debits the exact price and shows in /orders", async ({ page }) => {
    await loginAs(page, "customer");
    await expect(page).toHaveURL(/\/shop/, { timeout: 15_000 });

    const wallet = page.getByTestId("wallet-balance");
    await expect(wallet).toContainText("₹");
    const before = rupeesTextToPaise((await wallet.textContent()) ?? "");

    // Pick a life-saving medicine priced under ₹1,000 (INS-GLA-100 is ₹899 in the seed).
    const card = page.locator('[data-testid="medicine-card"][data-sku="INS-GLA-100"]');
    await expect(card).toBeVisible({ timeout: 15_000 });
    await expect(card.getByTestId("life-saving-badge")).toBeVisible();
    const price = Number(await card.getAttribute("data-price-paise"));
    expect(price).toBeGreaterThan(0);
    expect(price).toBeLessThan(100_000);
    expect(before, "wallet must cover the item").toBeGreaterThanOrEqual(price);

    const addButton = card.getByTestId("add-to-cart");
    if (await addButton.count()) await addButton.click();

    const orderResponse = page.waitForResponse(
      (res) => res.url().includes("/api/v1/orders") && res.request().method() === "POST",
      { timeout: 20_000 },
    );
    await page.getByTestId("place-order").click();
    const placed = await orderResponse;
    expect(placed.ok(), "POST /api/v1/orders should succeed").toBeTruthy();
    const orderNo = ((await placed.json()) as { order_no: string }).order_no;
    expect(orderNo).toBeTruthy();

    await expect(page.getByTestId("order-placed")).toBeVisible({ timeout: 20_000 });
    await expect
      .poll(async () => rupeesTextToPaise((await wallet.textContent()) ?? ""), { timeout: 15_000 })
      .toBe(before - price);

    // Sessions live in memory: use the in-app link instead of page.goto("/orders").
    await page.getByRole("link", { name: "My orders" }).click();
    await expect(page).toHaveURL(/\/orders/, { timeout: 15_000 });
    await expect(page.getByText(orderNo, { exact: true })).toBeVisible({ timeout: 15_000 });

    await page.screenshot({ path: evidencePath("ac2-orders.png"), fullPage: true });
  });

  test("[MA-002][AC-3] shop search filters by name or SKU and clears back to 30", async ({ page }) => {
    await loginAs(page, "customer");
    await expect(page).toHaveURL(/\/shop/, { timeout: 15_000 });

    const cards = page.getByTestId("medicine-card");
    await expect(cards).toHaveCount(30, { timeout: 15_000 });

    const search = page.getByTestId("shop-search");
    await search.fill("insulin");

    await expect
      .poll(async () => cards.count(), { timeout: 10_000 })
      .toBeGreaterThanOrEqual(1);
    expect(await cards.count()).toBeLessThan(30);
    await expect(cards.filter({ hasText: /INS-GLA-100/i })).toHaveCount(1);

    await search.fill("");
    await expect(cards).toHaveCount(30, { timeout: 10_000 });
  });

  test("[MA-002][AC-4] rider cannot open customer shop (route guard)", async ({ page }) => {
    await loginAs(page, "rider");
    await expect(page).toHaveURL(/\/rider/, { timeout: 15_000 });

    await page.getByTestId("nav-shop").click();
    await expect(page).toHaveURL(/\/rider/, { timeout: 15_000 });
    await expect(page.getByTestId("medicine-card")).toHaveCount(0);
    await expect(page.getByRole("heading", { name: /Shop medicines/i })).not.toBeVisible();
  });
});

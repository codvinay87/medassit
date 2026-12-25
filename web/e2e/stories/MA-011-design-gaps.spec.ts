import fs from "node:fs";
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { loginAs } from "../fixtures/auth";
import { apiBase } from "../fixtures/call-precondition";
import {
  bearer,
  bookAmbulanceViaApi,
  driverRequests,
  LIFE_SAVING_SKU,
  placeOrder,
  placeOrderForRider,
  STANDARD_SKU,
  storeSetStatus,
  tokenFor,
} from "../fixtures/role-precondition";
import {
  cancelActiveAmbulanceRequestsForDriver,
  createEscalatedTicket,
  fetchTicketDetail,
  navigateToTicketsList,
} from "../fixtures/ticket-precondition";

const EVIDENCE_DIR = path.resolve(__dirname, "../../../docs/agile/evidence/MA-011");

function evidencePath(name: string): string {
  fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
  return path.join(EVIDENCE_DIR, name);
}

/**
 * Every button on the page must be at least 48 px tall (touch target).
 * Looks at the app's own DOM only (the Next.js dev-tools badge lives in a shadow root and is not our UI).
 */
async function expectButtonsAtLeast48(page: Page): Promise<void> {
  const buttons = await page.evaluate(() =>
    Array.from(document.querySelectorAll("button")).map((b) => ({
      label: (b.textContent ?? "").trim(),
      height: b.getBoundingClientRect().height,
    })),
  );
  expect(buttons.length).toBeGreaterThan(0);
  for (const b of buttons) {
    expect(b.height, `button "${b.label}" height`).toBeGreaterThanOrEqual(47.5);
  }
}

async function openTicket(page: Page, ticketNo: string): Promise<void> {
  await navigateToTicketsList(page);
  await page.getByRole("link", { name: ticketNo }).click();
  await expect(page.getByTestId("ticket-detail")).toBeVisible({ timeout: 30_000 });
}

test.describe("MA-011 ambulance booking sheet and driver page", () => {
  test.describe.configure({ mode: "serial" });

  let ticketE: Awaited<ReturnType<typeof createEscalatedTicket>>;
  let distanceKm: number;

  test.beforeAll(async ({ request }) => {
    await cancelActiveAmbulanceRequestsForDriver(request);
    ticketE = await createEscalatedTicket(request);
  });

  test("[MA-011][AC-1] booking sheet opens and is gated", async ({ page, request }) => {
    const bookingPosts: string[] = [];
    page.on("request", (req) => {
      if (req.method() === "POST" && req.url().includes("/ambulance-requests")) {
        bookingPosts.push(req.url());
      }
    });

    await loginAs(page, "medical_support");
    await openTicket(page, ticketE.ticketNo);
    await expect(page.getByTestId("ticket-status")).toContainText(/escalated/i);

    // Expected customer details from the call-script API.
    const support = await tokenFor(request, "support@demo");
    const script = (await (
      await request.get(`${apiBase()}/api/v1/orders/${ticketE.orderId}/call-script`, {
        headers: bearer(support),
      })
    ).json()) as { customer: { name: string; phone_e164: string; address: string } };

    await page.getByTestId("book-ambulance").click();

    const dialog = page.getByRole("dialog", { name: "Book ambulance" });
    await expect(dialog).toBeVisible();
    await expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(bookingPosts, "no POST before confirming").toHaveLength(0);

    const ticketNoEl = dialog.getByTestId("amb-ticket-no");
    await expect(ticketNoEl).toHaveText(ticketE.ticketNo);
    await expect(ticketNoEl).toHaveClass(/font-mono/);
    await expect(dialog.getByTestId("amb-customer-name")).toHaveText(script.customer.name);
    await expect(dialog.getByTestId("amb-customer-phone")).toHaveText(script.customer.phone_e164);
    await expect(dialog.getByTestId("amb-customer-address")).toHaveText(script.customer.address);

    const options = await dialog.getByTestId("amb-reason").locator("option").allInnerTexts();
    expect(options).toEqual(["Customer requested", "Agent judgement", "No response and risk"]);
    await expect(
      dialog.getByText("Also advise the customer to call 112 if life-threatening."),
    ).toBeVisible();

    const submit = dialog.getByTestId("amb-submit");
    await expect(submit).toHaveAccessibleName("Book ambulance");
    await expect(submit).toBeDisabled();
    const verify = dialog.getByTestId("amb-verify");
    await expect(
      dialog.getByText("I have verified with the customer that an ambulance is needed"),
    ).toBeVisible();
    await verify.check();
    await expect(submit).toBeEnabled();
    await verify.uncheck();
    await expect(submit).toBeDisabled();

    await page.screenshot({ path: evidencePath("ac1-booking-sheet.png"), fullPage: true });

    await dialog.getByRole("button", { name: `Back to ${ticketE.ticketNo}` }).click();
    await expect(dialog).toHaveCount(0);
    expect(bookingPosts, "closing the sheet sends no booking").toHaveLength(0);
    await expect(page.getByTestId("ticket-status")).toContainText(/escalated/i);
  });

  test("[MA-011][AC-2] booking result", async ({ page }) => {
    await loginAs(page, "medical_support");
    await openTicket(page, ticketE.ticketNo);

    // Slow the real call a little so the pending label can be observed.
    await page.route("**/api/v1/tickets/*/ambulance-requests", async (route) => {
      if (route.request().method() === "POST") {
        await new Promise((r) => setTimeout(r, 1500));
      }
      await route.continue();
    });

    await page.getByTestId("book-ambulance").click();
    const dialog = page.getByRole("dialog", { name: "Book ambulance" });
    await dialog.getByTestId("amb-verify").check();

    const bookPromise = page.waitForResponse(
      (res) =>
        res.url().includes(`/tickets/${ticketE.ticketId}/ambulance-requests`) &&
        res.request().method() === "POST",
    );
    await dialog.getByTestId("amb-submit").click();
    await expect(dialog.getByTestId("amb-submit")).toHaveText("Assigning nearest driver...");

    const bookRes = await bookPromise;
    expect(bookRes.status()).toBe(200);
    expect(bookRes.request().headers()["idempotency-key"]).toBe(`web-amb-${ticketE.ticketId}`);
    const body = (await bookRes.json()) as { distance_km: number };
    distanceKm = body.distance_km;

    const assigned = dialog.getByTestId("amb-assigned");
    await expect(assigned).toContainText("Nearest driver assigned automatically");
    await expect(assigned).toContainText(`${body.distance_km} km away`);
    await expect(dialog.getByTestId("amb-form")).toHaveCount(0);

    for (const [key, label] of [
      ["assigned", "Assigned"],
      ["en-route", "En route"],
      ["arrived", "Arrived"],
      ["handed-over", "Handed over"],
    ]) {
      const step = dialog.getByTestId(`amb-step-${key}`);
      await expect(step).toHaveText(label);
      await expect(step).toHaveAttribute("data-active", key === "assigned" ? "true" : "false");
    }

    await page.screenshot({ path: evidencePath("ac2-booking-assigned.png"), fullPage: true });

    await dialog.getByRole("button", { name: `Back to ${ticketE.ticketNo}` }).click();
    await expect(dialog).toHaveCount(0);
    await expect(page.getByTestId("ticket-status")).toContainText(/AMBULANCE ASSIGNED/i, {
      timeout: 20_000,
    });
  });

  test("[MA-011][AC-3] driver start session", async ({ page, request }) => {
    const mine = await driverRequests(request);
    const job = mine.find((r) => r.ticket_no === ticketE.ticketNo);
    expect(job?.status).toBe("ASSIGNED");

    await loginAs(page, "ambulance_driver");
    await expect(page).toHaveURL(/\/driver/, { timeout: 15_000 });

    const reach = page.getByTestId("driver-reach");
    await expect(reach).toContainText("Reach here");
    await expect(reach).toContainText(job!.delivery_address);
    await expect(reach).toContainText(`${distanceKm} km`);
    await expect(reach).toContainText(ticketE.ticketNo);
    await expect(reach).toHaveClass(/bg-error/);

    const action = page.getByTestId("driver-action-btn");
    await expect(action).toHaveText("Start session");
    await expect(action).toBeEnabled();
    await expect(page.getByRole("heading", { name: "Past jobs today" })).toBeVisible();
    await page.screenshot({ path: evidencePath("ac3-driver-assigned.png"), fullPage: true });

    const post = page.waitForResponse(
      (res) =>
        res.url().includes(`/ambulance-requests/${job!.id}/status`) &&
        res.request().method() === "POST",
    );
    await action.click();
    const res = await post;
    expect(res.status()).toBe(200);
    expect(res.request().postDataJSON()).toEqual({ status: "en_route" });

    await expect(page.getByTestId("driver-status-pill")).toHaveText("En route… arriving");
    await expect(action).toBeDisabled();
    await expectButtonsAtLeast48(page);
  });

  test("[MA-011][AC-4] driver arrive and hand over", async ({ page, request }) => {
    test.setTimeout(150_000);
    // Fresh job so the whole EN_ROUTE -> ARRIVED wait is watched on one page without a reload.
    await cancelActiveAmbulanceRequestsForDriver(request);
    const ticketF = await createEscalatedTicket(request);
    await bookAmbulanceViaApi(request, ticketF.ticketId);
    const job = (await driverRequests(request)).find((r) => r.ticket_no === ticketF.ticketNo);
    expect(job?.status).toBe("ASSIGNED");

    await loginAs(page, "ambulance_driver");
    const action = page.getByTestId("driver-action-btn");
    await expect(action).toHaveText("Start session", { timeout: 15_000 });
    await action.click();
    await expect(page.getByTestId("driver-status-pill")).toHaveText("En route… arriving");

    let polls = 0;
    let handoverPosts = 0;
    page.on("request", (req) => {
      if (req.method() === "GET" && req.url().includes("/api/v1/ambulance-requests?mine=true")) {
        polls += 1;
      }
      if (req.method() === "POST" && req.url().includes(`/ambulance-requests/${job!.id}/status`)) {
        handoverPosts += 1;
      }
    });

    // No clicks: the page must refetch by itself.
    await expect(page.getByTestId("driver-status-pill")).toHaveText("Arrived", { timeout: 30_000 });
    expect(polls, "page refetched by itself").toBeGreaterThan(0);
    await expect(action).toHaveText("Handed over");
    await expect(action).toBeEnabled();

    await action.click();
    const confirm = page.getByTestId("handover-confirm");
    await expect(confirm).toContainText("Confirm handover?");
    expect(handoverPosts, "no POST before confirming").toBe(0);
    await confirm.getByRole("button", { name: "Cancel" }).click();
    await expect(confirm).toHaveCount(0);
    expect(handoverPosts).toBe(0);

    await action.click();
    const post = page.waitForResponse(
      (res) =>
        res.url().includes(`/ambulance-requests/${job!.id}/status`) &&
        res.request().method() === "POST",
    );
    await page.getByRole("button", { name: "Yes, handed over" }).click();
    const res = await post;
    expect(res.status()).toBe(200);
    expect(res.request().postDataJSON()).toEqual({ status: "handed_over" });

    await expect(page.getByTestId("driver-status-pill")).toHaveText("Handed over");
    await expect(action).toHaveText("Session completed");
    await expect(action).toBeDisabled();
    const pastRow = page
      .getByTestId("driver-past-job")
      .filter({ hasText: job!.delivery_address })
      .filter({ hasText: ticketF.ticketNo });
    await expect(pastRow).toBeVisible();
    await expect(pastRow).toContainText("Handed over");
    await page.screenshot({ path: evidencePath("ac4-driver-completed.png"), fullPage: true });

    const detail = await fetchTicketDetail(request, ticketF.ticketId);
    expect(detail.ticket.status).toBe("AMBULANCE_COMPLETED");
  });
});

test.describe("MA-011 rider page", () => {
  test.describe.configure({ mode: "serial" });

  let priority: Awaited<ReturnType<typeof placeOrderForRider>>;
  let standard: Awaited<ReturnType<typeof placeOrderForRider>>;

  test.beforeAll(async ({ request }) => {
    priority = await placeOrderForRider(request, [LIFE_SAVING_SKU]);
    standard = await placeOrderForRider(request, [STANDARD_SKU]);
  });

  test("[MA-011][AC-5] rider layout", async ({ page, request }) => {
    const rider = await tokenFor(request, "rider1@demo");
    const list = (await (
      await request.get(`${apiBase()}/api/v1/deliveries?mine=true`, { headers: bearer(rider) })
    ).json()) as { deliveries: Array<{ order_no: string; area_name: string; store_code: string }> };
    const prio = list.deliveries.find((d) => d.order_no === priority.orderNo)!;
    expect(prio).toBeTruthy();

    await loginAs(page, "rider");
    await expect(page).toHaveURL(/\/rider/, { timeout: 15_000 });
    await expect(page.getByRole("heading", { name: "Assigned deliveries" })).toBeVisible();

    const pCard = page.getByTestId(`delivery-card-${priority.orderNo}`);
    await expect(pCard).toBeVisible({ timeout: 20_000 });
    await expect(pCard).toHaveClass(/border-error/);
    await expect(pCard).toHaveClass(/border-2/);
    await expect(pCard.getByText(priority.orderNo)).toHaveClass(/font-mono/);
    await expect(pCard).toContainText("Priority: life-saving medicine");
    await expect(pCard).toContainText(`Area: ${prio.area_name}`);
    await expect(pCard).toContainText("Pickup: DS-SAKET-01");
    expect(prio.store_code).toBe("DS-SAKET-01");
    const pText = (await pCard.innerText()).toLowerCase();
    expect(pText).not.toContain("insulin");
    expect(pText).not.toContain("glargine");

    const sCard = page.getByTestId(`delivery-card-${standard.orderNo}`);
    await expect(sCard).toBeVisible();
    await expect(sCard).toContainText("Standard");

    for (const card of [pCard, sCard]) {
      for (const id of ["rider-picked-btn", "rider-delivered-btn"]) {
        const box = await card.getByTestId(id).boundingBox();
        expect(box!.height).toBeGreaterThanOrEqual(47.5);
      }
    }
    await expect(pCard.getByRole("button", { name: "Picked up" })).toBeVisible();
    await expect(pCard.getByRole("button", { name: "Delivered" })).toBeVisible();

    await page.screenshot({ path: evidencePath("ac5-rider.png"), fullPage: true });
  });

  test("[MA-011][AC-6] rider actions", async ({ page }) => {
    await loginAs(page, "rider");
    const pCard = page.getByTestId(`delivery-card-${priority.orderNo}`);
    await expect(pCard).toBeVisible({ timeout: 20_000 });
    const picked = pCard.getByTestId("rider-picked-btn");
    const delivered = pCard.getByTestId("rider-delivered-btn");

    const statusPosts: Array<{ url: string; body: unknown }> = [];
    page.on("request", (req) => {
      if (req.method() === "POST" && req.url().includes("/deliveries/")) {
        statusPosts.push({ url: req.url(), body: req.postDataJSON() });
      }
    });

    const pickedRes = page.waitForResponse(
      (r) => r.url().includes("/deliveries/") && r.request().method() === "POST",
    );
    await picked.click();
    expect((await pickedRes).status()).toBe(200);
    expect(statusPosts[0].body).toEqual({ status: "picked_up" });
    await expect(picked).toHaveText("Picked up ✓");
    await expect(picked).toBeDisabled();

    await delivered.click();
    await expect(delivered).toHaveText("Tap to confirm");
    expect(statusPosts, "first Delivered tap sends nothing").toHaveLength(1);

    const deliveredRes = page.waitForResponse(
      (r) => r.url().includes("/deliveries/") && r.request().method() === "POST",
    );
    await delivered.click();
    expect((await deliveredRes).status()).toBe(200);
    expect(statusPosts[1].body).toEqual({ status: "delivered" });
    await expect(delivered).toHaveText("Delivered ✓");
    await expect(delivered).toBeDisabled();

    const toast = page.getByRole("status").filter({ hasText: "Medical support has been notified" });
    await expect(toast).toBeVisible();
  });

  test("[MA-011][AC-6] standard delivery shows no toast", async ({ page }) => {
    await loginAs(page, "rider");
    const sCard = page.getByTestId(`delivery-card-${standard.orderNo}`);
    await expect(sCard).toBeVisible({ timeout: 20_000 });
    const delivered = sCard.getByTestId("rider-delivered-btn");
    await delivered.click();
    await expect(delivered).toHaveText("Tap to confirm");
    const res = page.waitForResponse(
      (r) => r.url().includes("/deliveries/") && r.request().method() === "POST",
    );
    await delivered.click();
    expect((await res).status()).toBe(200);
    await expect(delivered).toHaveText("Delivered ✓");
    await expect(page.getByRole("status").filter({ hasText: "Medical support" })).toHaveCount(0);
  });
});

test.describe("MA-011 store page", () => {
  test.describe.configure({ mode: "serial" });

  let priority: Awaited<ReturnType<typeof placeOrder>>;
  let standard: Awaited<ReturnType<typeof placeOrder>>;

  test.beforeAll(async ({ request }) => {
    standard = await placeOrder(request, [STANDARD_SKU]);
    priority = await placeOrder(request, [LIFE_SAVING_SKU]);
  });

  test("[MA-011][AC-7] store layout", async ({ page, request }) => {
    const store = await tokenFor(request, "store1@demo");
    const api = (await (
      await request.get(`${apiBase()}/api/v1/store/orders`, { headers: bearer(store) })
    ).json()) as { orders: Array<{ has_life_saving: boolean; item_count: number }> };

    await loginAs(page, "store_operator");
    await expect(page).toHaveURL(/\/store/, { timeout: 15_000 });

    const code = page.getByTestId("store-code");
    await expect(code).toHaveText("DS-SAKET-01", { timeout: 20_000 });
    await expect(code).toHaveClass(/font-mono/);
    await expect(page.getByTestId("store-open-chip")).toHaveText(`Open: ${api.orders.length} orders`);
    await expect(page.getByTestId("store-priority-chip")).toHaveText(
      `Priority: ${api.orders.filter((o) => o.has_life_saving).length}`,
    );

    for (const [key, title] of [
      ["new", "New"],
      ["packing", "Packing"],
      ["ready", "Ready for rider"],
      ["handed", "Handed over"],
    ]) {
      const col = page.getByTestId(`store-col-${key}`);
      await expect(col.getByRole("heading", { name: title, exact: true })).toBeVisible();
      await expect(page.getByTestId(`store-count-${key}`)).toBeVisible();
    }
    await expect(page.getByTestId("store-count-packing")).toHaveText("0");

    const newCol = page.getByTestId("store-col-new");
    const pCard = newCol.getByTestId(`store-card-${priority.orderNo}`);
    const sCard = newCol.getByTestId(`store-card-${standard.orderNo}`);
    await expect(pCard).toBeVisible();
    await expect(sCard).toBeVisible();
    const pBox = (await pCard.boundingBox())!;
    const sBox = (await sCard.boundingBox())!;
    expect(pBox.x).toBeCloseTo(sBox.x, 0);
    expect(pBox.y).toBeLessThan(sBox.y);

    await expect(pCard).toHaveClass(/border-error/);
    await expect(pCard).toHaveClass(/border-2/);
    await expect(pCard.getByText(priority.orderNo)).toHaveClass(/font-mono/);
    await expect(pCard).toContainText("Life-saving – pack first");
    await expect(pCard).toContainText(/\d+ items/);
    await expect(pCard).toContainText(/(just now|\d+ min ago)/);
    await expect(sCard).toContainText(/\d+ items/);
    await expect(sCard).toContainText(/(just now|\d+ min ago)/);

    for (const btn of await page.getByTestId("store-action-btn").all()) {
      const box = await btn.boundingBox();
      expect(box!.height).toBeGreaterThanOrEqual(47.5);
    }

    await page.screenshot({ path: evidencePath("ac7-store.png"), fullPage: true });
  });

  test("[MA-011][AC-8] store actions", async ({ page }) => {
    await loginAs(page, "store_operator");
    const card = page.getByTestId(`store-card-${priority.orderNo}`);
    await expect(page.getByTestId("store-col-new").getByTestId(`store-card-${priority.orderNo}`)).toBeVisible({
      timeout: 20_000,
    });

    const count = async (key: string) =>
      Number(await page.getByTestId(`store-count-${key}`).innerText());
    const newBefore = await count("new");
    const readyBefore = await count("ready");
    const handedBefore = await count("handed");

    const posts: unknown[] = [];
    page.on("request", (req) => {
      if (req.method() === "POST" && req.url().includes("/store/orders/")) {
        posts.push(req.postDataJSON());
      }
    });

    const packedRes = page.waitForResponse(
      (r) => r.url().includes("/store/orders/") && r.request().method() === "POST",
    );
    await card.getByRole("button", { name: "Mark packed" }).click();
    expect((await packedRes).status()).toBe(200);
    expect(posts[0]).toEqual({ status: "packed" });
    await expect(
      page.getByTestId("store-col-ready").getByTestId(`store-card-${priority.orderNo}`),
    ).toBeVisible();
    await expect(page.getByTestId("store-count-new")).toHaveText(String(newBefore - 1));
    await expect(page.getByTestId("store-count-ready")).toHaveText(String(readyBefore + 1));

    const handedRes = page.waitForResponse(
      (r) => r.url().includes("/store/orders/") && r.request().method() === "POST",
    );
    await card.getByRole("button", { name: "Mark Handed over" }).click();
    expect((await handedRes).status()).toBe(200);
    expect(posts[1]).toEqual({ status: "handed_to_rider" });
    const done = page.getByTestId("store-col-handed").getByTestId(`store-card-${priority.orderNo}`);
    await expect(done).toBeVisible();
    await expect(done.getByRole("button")).toHaveCount(0);
    await expect(page.getByTestId("store-count-ready")).toHaveText(String(readyBefore));
    await expect(page.getByTestId("store-count-handed")).toHaveText(String(handedBefore + 1));
    await expect(page.getByTestId("store-count-packing")).toHaveText("0");
  });
});

test.describe("MA-011 permissions", () => {
  test("[MA-011][AC-9] additive API fields", async ({ request }) => {
    const order = await placeOrderForRider(request, [LIFE_SAVING_SKU]);
    const rider = await tokenFor(request, "rider1@demo");
    const deliveries = (await (
      await request.get(`${apiBase()}/api/v1/deliveries?mine=true`, { headers: bearer(rider) })
    ).json()) as { deliveries: Array<Record<string, unknown>> };
    const d = deliveries.deliveries.find((x) => x.order_no === order.orderNo)!;
    expect(d.has_life_saving).toBe(true);
    expect(String(d.area_name)).not.toBe("");
    expect(String(d.store_code)).not.toBe("");
    for (const k of ["delivery_id", "status", "order_id", "order_no", "order_status"]) {
      expect(d, k).toHaveProperty(k);
    }

    const pending = await placeOrder(request, [STANDARD_SKU]);
    const store = await tokenFor(request, "store1@demo");
    const orders = (await (
      await request.get(`${apiBase()}/api/v1/store/orders`, { headers: bearer(store) })
    ).json()) as { orders: Array<Record<string, unknown>> };
    const o = orders.orders.find((x) => x.order_no === pending.orderNo)!;
    expect(typeof o.has_life_saving).toBe("boolean");
    expect(Number.isInteger(o.item_count)).toBeTruthy();
    expect(o.store_code).toBe("DS-SAKET-01");
    for (const k of ["order_id", "order_no", "status", "customer_name", "placed_at"]) {
      expect(o, k).toHaveProperty(k);
    }
    await storeSetStatus(request, pending.orderId, "packed");
  });

  test("[MA-011][AC-10] role API 403 matrix", async ({ request }) => {
    const rider = await tokenFor(request, "rider1@demo");
    const store = await tokenFor(request, "store1@demo");
    const support = await tokenFor(request, "support@demo");
    const driver = await tokenFor(request, "driver1@demo");
    const base = apiBase();
    const anyTicket = "00000000-0000-0000-0000-000000000001";

    const calls = [
      await request.get(`${base}/api/v1/store/orders`, { headers: bearer(rider) }),
      await request.get(`${base}/api/v1/deliveries?mine=true`, { headers: bearer(store) }),
      await request.get(`${base}/api/v1/ambulance-requests?mine=true`, { headers: bearer(support) }),
      await request.get(`${base}/api/v1/store/orders`, { headers: bearer(driver) }),
      await request.post(`${base}/api/v1/tickets/${anyTicket}/ambulance-requests`, {
        headers: { ...bearer(driver), "Idempotency-Key": "web-amb-ma011-403" },
      }),
    ];
    for (const res of calls) {
      expect(res.status()).toBe(403);
      const body = (await res.json()) as { error?: { code?: string }; code?: string };
      expect(body.error?.code ?? body.code).toBe("FORBIDDEN");
    }
  });

  test("[MA-011][AC-11] route guard", async ({ page }) => {
    await loginAs(page, "customer");
    await expect(page).toHaveURL(/\/shop/, { timeout: 15_000 });
    for (const probe of ["nav-probe-rider", "nav-probe-driver", "nav-probe-store"]) {
      await page.getByTestId(probe).click({ force: true });
      await expect(page).toHaveURL(/\/shop/, { timeout: 15_000 });
      await expect(page.getByTestId("driver-action-btn")).toHaveCount(0);
      await expect(page.getByRole("heading", { name: "Assigned deliveries" })).toHaveCount(0);
      await expect(page.getByTestId("store-col-new")).toHaveCount(0);
    }
    await expect(page.getByRole("heading", { name: /Shop medicines/i })).toBeVisible();

    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page).toHaveURL(/\/login/, { timeout: 15_000 });

    await loginAs(page, "medical_support");
    await expect(page).toHaveURL(/\/alerts/, { timeout: 15_000 });
    for (const probe of ["nav-probe-rider", "nav-probe-driver", "nav-probe-store"]) {
      await page.getByTestId(probe).click({ force: true });
      await expect(page).toHaveURL(/\/alerts/, { timeout: 15_000 });
      await expect(page.getByTestId("driver-action-btn")).toHaveCount(0);
      await expect(page.getByRole("heading", { name: "Assigned deliveries" })).toHaveCount(0);
      await expect(page.getByTestId("store-col-new")).toHaveCount(0);
    }
  });
});

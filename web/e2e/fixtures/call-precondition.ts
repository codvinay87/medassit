import { expect, type APIRequestContext, type Page } from "@playwright/test";
import { demoPassword } from "./auth";

export function apiBase(): string {
  return (process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000").replace(/\/$/, "");
}

async function loginRequest(
  request: APIRequestContext,
  email: string,
): Promise<{ access_token: string }> {
  const res = await request.post(`${apiBase()}/api/v1/auth/login`, {
    data: { email, password: demoPassword() },
  });
  expect(res.ok(), `login failed for ${email}`).toBeTruthy();
  return res.json() as Promise<{ access_token: string }>;
}

function authHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

/**
 * Life-saving order through delivered → PENDING call task (via API).
 * Returns order_id and order_no for navigation.
 */
export async function createDeliveredLifeSavingOrder(
  request: APIRequestContext,
): Promise<{ orderId: string; orderNo: string }> {
  const customer = await loginRequest(request, "customer1@no-email.invalid");
  const customerAuth = authHeaders(customer.access_token);

  const orderRes = await request.post(`${apiBase()}/api/v1/orders`, {
    headers: {
      ...customerAuth,
      "Idempotency-Key": `e2e-ma003-${crypto.randomUUID()}`,
    },
    data: {
      store_code: "DS-SAKET-01",
      items: [{ sku: "INS-GLA-100", qty: 1 }],
    },
  });
  expect(orderRes.ok(), "customer place order").toBeTruthy();
  const placed = (await orderRes.json()) as { order_id: string; order_no: string };

  const store = await loginRequest(request, "store1@demo");
  const storeAuth = authHeaders(store.access_token);
  const oid = placed.order_id;

  let packed = await request.post(`${apiBase()}/api/v1/store/orders/${oid}/status`, {
    headers: storeAuth,
    data: { status: "packed" },
  });
  expect(packed.ok(), "store packed").toBeTruthy();

  let handed = await request.post(`${apiBase()}/api/v1/store/orders/${oid}/status`, {
    headers: storeAuth,
    data: { status: "handed_to_rider" },
  });
  expect(handed.ok(), "store handed to rider").toBeTruthy();

  const rider = await loginRequest(request, "rider1@demo");
  const riderAuth = authHeaders(rider.access_token);
  const listRes = await request.get(`${apiBase()}/api/v1/deliveries?mine=true`, {
    headers: riderAuth,
  });
  expect(listRes.ok(), "rider deliveries list").toBeTruthy();
  const deliveries = (await listRes.json()) as {
    deliveries: Array<{ delivery_id: string; order_id: string }>;
  };
  const delivery = deliveries.deliveries.find((d) => d.order_id === oid) ?? deliveries.deliveries[0];
  expect(delivery, "rider has a delivery for the order").toBeTruthy();

  const delivered = await request.post(
    `${apiBase()}/api/v1/deliveries/${delivery.delivery_id}/status`,
    {
      headers: riderAuth,
      data: { status: "delivered" },
    },
  );
  expect(delivered.ok(), "rider marked delivered").toBeTruthy();

  const orderCheck = await request.get(`${apiBase()}/api/v1/orders/${oid}`, {
    headers: authHeaders((await loginRequest(request, "support@demo")).access_token),
  });
  expect(orderCheck.ok()).toBeTruthy();
  const detail = (await orderCheck.json()) as { call_id: string | null };
  expect(detail.call_id, "PENDING call exists").toBeTruthy();

  return { orderId: oid, orderNo: placed.order_no };
}

/** Navigate from /alerts to the call screen without a full page reload after login. */
export async function openCallScreenFromAlerts(page: Page, orderNo: string): Promise<void> {
  const card = page.locator("li").filter({ has: page.getByTestId(`alert-order-${orderNo}`) });
  await expect(card).toBeVisible({ timeout: 20_000 });
  await card.getByRole("link", { name: "Open call screen" }).click();
  await expect(page).toHaveURL(/\/calls\//, { timeout: 15_000 });
  await expect(page.getByTestId("call-workspace")).toBeVisible({ timeout: 30_000 });
}

export async function startCallOnScreen(page: Page): Promise<void> {
  await page.getByTestId("start-call-btn").click();
  await expect(page.getByTestId("call-status-msg")).toContainText("Call started", { timeout: 15_000 });
}
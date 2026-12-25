import { expect, type APIRequestContext } from "@playwright/test";
import { demoPassword } from "./auth";
import { apiBase } from "./call-precondition";

/** Fake demo data only: seeded demo accounts and demo medicines, created through the API. */

export async function tokenFor(request: APIRequestContext, email: string): Promise<string> {
  const res = await request.post(`${apiBase()}/api/v1/auth/login`, {
    data: { email, password: demoPassword() },
  });
  expect(res.ok(), `login failed for ${email}`).toBeTruthy();
  return ((await res.json()) as { access_token: string }).access_token;
}

export function bearer(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export type PlacedOrder = { orderId: string; orderNo: string };

/** customer1 places an order at DS-SAKET-01 (status "placed"). */
export async function placeOrder(
  request: APIRequestContext,
  skus: Array<{ sku: string; qty: number }>,
): Promise<PlacedOrder> {
  const customer = await tokenFor(request, "customer1@no-email.invalid");
  const res = await request.post(`${apiBase()}/api/v1/orders`, {
    headers: { ...bearer(customer), "Idempotency-Key": `e2e-ma011-${crypto.randomUUID()}` },
    data: { store_code: "DS-SAKET-01", items: skus },
  });
  expect(res.ok(), "customer place order").toBeTruthy();
  const body = (await res.json()) as { order_id: string; order_no: string };
  return { orderId: body.order_id, orderNo: body.order_no };
}

export async function storeSetStatus(
  request: APIRequestContext,
  orderId: string,
  status: "packed" | "handed_to_rider",
): Promise<void> {
  const store = await tokenFor(request, "store1@demo");
  const res = await request.post(`${apiBase()}/api/v1/store/orders/${orderId}/status`, {
    headers: bearer(store),
    data: { status },
  });
  expect(res.ok(), `store ${status}`).toBeTruthy();
}

/** Places an order, then the store packs it and hands it to rider1 (delivery stays "assigned"). */
export async function placeOrderForRider(
  request: APIRequestContext,
  skus: Array<{ sku: string; qty: number }>,
): Promise<PlacedOrder> {
  const order = await placeOrder(request, skus);
  await storeSetStatus(request, order.orderId, "packed");
  await storeSetStatus(request, order.orderId, "handed_to_rider");
  return order;
}

export const LIFE_SAVING_SKU = { sku: "INS-GLA-100", qty: 1 };
export const STANDARD_SKU = { sku: "MED-010", qty: 1 };

/** Support books an ambulance through the API (used when the UI path is not under test). */
export async function bookAmbulanceViaApi(
  request: APIRequestContext,
  ticketId: string,
): Promise<{ ambulance_request_id: string; distance_km: number }> {
  const support = await tokenFor(request, "support@demo");
  const res = await request.post(`${apiBase()}/api/v1/tickets/${ticketId}/ambulance-requests`, {
    headers: { ...bearer(support), "Idempotency-Key": `web-amb-${ticketId}` },
  });
  expect(res.ok(), "book ambulance via API").toBeTruthy();
  return res.json() as Promise<{ ambulance_request_id: string; distance_km: number }>;
}

export async function driverRequests(
  request: APIRequestContext,
): Promise<Array<{ id: string; status: string; delivery_address: string; ticket_no: string }>> {
  const driver = await tokenFor(request, "driver1@demo");
  const res = await request.get(`${apiBase()}/api/v1/ambulance-requests?mine=true`, {
    headers: bearer(driver),
  });
  expect(res.ok()).toBeTruthy();
  return ((await res.json()) as { items: Array<{ id: string; status: string; delivery_address: string; ticket_no: string }> }).items;
}

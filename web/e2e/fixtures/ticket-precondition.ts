import { expect, type APIRequestContext, type Page } from "@playwright/test";
import { demoPassword } from "./auth";
import { apiBase, createDeliveredLifeSavingOrder } from "./call-precondition";
import { internalTokenForWebhooks } from "./repo-env";

const SYMPTOM_TEXT = "feeling dizzy and sweating";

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

export type TicketFixture = {
  ticketId: string;
  ticketNo: string;
  orderId: string;
  orderNo: string;
  callId: string;
  sessionCode: string;
};

async function startCallForOrder(
  request: APIRequestContext,
  orderId: string,
  supportToken: string,
): Promise<{ callId: string; ticketId: string; ticketNo: string }> {
  const orderRes = await request.get(`${apiBase()}/api/v1/orders/${orderId}`, {
    headers: authHeaders(supportToken),
  });
  expect(orderRes.ok()).toBeTruthy();
  const order = (await orderRes.json()) as { call_id: string };
  expect(order.call_id).toBeTruthy();

  const start = await request.post(`${apiBase()}/api/v1/calls/${order.call_id}/start`, {
    headers: authHeaders(supportToken),
  });
  expect(start.ok(), "call start").toBeTruthy();
  const started = (await start.json()) as { ticket_id: string };

  const detail = await request.get(`${apiBase()}/api/v1/tickets/${started.ticket_id}`, {
    headers: authHeaders(supportToken),
  });
  expect(detail.ok()).toBeTruthy();
  const body = (await detail.json()) as { ticket: { ticket_no: string } };

  return {
    callId: order.call_id,
    ticketId: started.ticket_id,
    ticketNo: body.ticket.ticket_no,
  };
}

async function runCheckinWebhooks(
  request: APIRequestContext,
  checkinId: string,
  sessionCode: string,
): Promise<void> {
  const wh = { "X-Internal-Token": internalTokenForWebhooks() };
  const sent = await request.post(`${apiBase()}/webhooks/n8n/checkin-sent`, {
    headers: wh,
    data: {
      checkin_id: checkinId,
      results: [
        {
          channel: "telegram",
          status: "sent",
          provider_message_id: `e2e-${crypto.randomUUID()}`,
        },
      ],
    },
  });
  expect(sent.ok(), `checkin-sent webhook HTTP ${sent.status()}`).toBeTruthy();

  const reply = await request.post(`${apiBase()}/webhooks/n8n/reply`, {
    headers: wh,
    data: {
      channel: "telegram",
      text: `2 ${sessionCode}`,
      provider_message_id: `e2e-${crypto.randomUUID()}`,
    },
  });
  expect(reply.ok(), "reply webhook").toBeTruthy();
}

/** OPEN ticket after call start (optional symptom). */
export async function createOpenTicket(
  request: APIRequestContext,
  options?: { withSymptom?: boolean },
): Promise<TicketFixture> {
  const { orderId, orderNo } = await createDeliveredLifeSavingOrder(request);
  const support = await loginRequest(request, "support@demo");
  const token = support.access_token;
  const { callId, ticketId, ticketNo } = await startCallForOrder(request, orderId, token);

  if (options?.withSymptom) {
    const sym = await request.post(`${apiBase()}/api/v1/tickets/${ticketId}/symptoms`, {
      headers: authHeaders(token),
      data: { text: SYMPTOM_TEXT, severity: "moderate" },
    });
    expect(sym.ok()).toBeTruthy();
  }

  return {
    ticketId,
    ticketNo,
    orderId,
    orderNo,
    callId,
    sessionCode: "",
  };
}

/** NEEDS_CALLBACK ticket with one symptom and inbound TALK reply. */
export async function createNeedsCallbackTicket(
  request: APIRequestContext,
): Promise<TicketFixture> {
  const { orderId, orderNo } = await createDeliveredLifeSavingOrder(request);
  const support = await loginRequest(request, "support@demo");
  const token = support.access_token;
  const { callId, ticketId, ticketNo } = await startCallForOrder(request, orderId, token);

  const sym = await request.post(`${apiBase()}/api/v1/tickets/${ticketId}/symptoms`, {
    headers: authHeaders(token),
    data: { text: SYMPTOM_TEXT, severity: "moderate" },
  });
  expect(sym.ok()).toBeTruthy();

  const done = await request.post(`${apiBase()}/api/v1/calls/${callId}/complete`, {
    headers: authHeaders(token),
    data: { outcome: "reached_ok" },
  });
  expect(done.ok(), "call complete").toBeTruthy();
  const completed = (await done.json()) as { checkin_id: string; session_code: string };

  await runCheckinWebhooks(request, completed.checkin_id, completed.session_code);

  return {
    ticketId,
    ticketNo,
    orderId,
    orderNo,
    callId,
    sessionCode: completed.session_code,
  };
}

/** ESCALATED ticket (after NEEDS_CALLBACK recipe). */
export async function createEscalatedTicket(request: APIRequestContext): Promise<TicketFixture> {
  const base = await createNeedsCallbackTicket(request);
  const support = await loginRequest(request, "support@demo");
  const esc = await request.post(
    `${apiBase()}/api/v1/tickets/${base.ticketId}/transition`,
    {
      headers: authHeaders(support.access_token),
      data: { event: "agent_escalate" },
    },
  );
  expect(esc.ok()).toBeTruthy();
  return base;
}

/** Cancel active ambulance jobs for driver1 so booking can assign a driver. */
export async function cancelActiveAmbulanceRequestsForDriver(
  request: APIRequestContext,
): Promise<void> {
  const driver = await loginRequest(request, "driver1@demo");
  const list = await request.get(`${apiBase()}/api/v1/ambulance-requests?mine=true`, {
    headers: authHeaders(driver.access_token),
  });
  expect(list.ok()).toBeTruthy();
  const body = (await list.json()) as {
    items: Array<{ id: string; status: string }>;
  };
  const active = new Set(["REQUESTED", "ASSIGNED", "EN_ROUTE", "ARRIVED"]);
  for (const item of body.items) {
    if (!active.has(item.status)) continue;
    const cancel = await request.post(
      `${apiBase()}/api/v1/ambulance-requests/${item.id}/status`,
      {
        headers: authHeaders(driver.access_token),
        data: { status: "cancelled" },
      },
    );
    expect(cancel.ok()).toBeTruthy();
  }
}

export async function fetchTicketDetail(
  request: APIRequestContext,
  ticketId: string,
): Promise<{
  ticket: { closed_at: string | null; status: string };
  timeline: unknown[];
  messages: unknown[];
  costs: Array<{ amount_inr: number }>;
}> {
  const support = await loginRequest(request, "support@demo");
  const res = await request.get(`${apiBase()}/api/v1/tickets/${ticketId}`, {
    headers: authHeaders(support.access_token),
  });
  expect(res.ok()).toBeTruthy();
  return res.json() as Promise<{
    ticket: { closed_at: string | null; status: string };
    timeline: unknown[];
    messages: unknown[];
    costs: Array<{ amount_inr: number }>;
    symptoms: Array<{ text: string; severity: string }>;
  }>;
}

export async function openTicketFromAlerts(page: Page, ticketNo: string): Promise<void> {
  await navigateToTicketsList(page);
  await page.getByRole("link", { name: ticketNo }).click();
  await expect(page.getByTestId("ticket-detail")).toBeVisible({ timeout: 30_000 });
}

/** Tickets list link lives on `/alerts`, not on ticket detail. */
export async function navigateToTicketsList(page: Page): Promise<void> {
  if (!page.url().includes("/alerts")) {
    await page.getByRole("link", { name: "Live alerts" }).click();
    await expect(page).toHaveURL(/\/alerts/, { timeout: 15_000 });
  }
  await page.getByRole("link", { name: "Tickets" }).click();
  await expect(page).toHaveURL(/\/tickets/, { timeout: 15_000 });
}
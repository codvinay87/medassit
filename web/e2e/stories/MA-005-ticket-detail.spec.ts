import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { loginAs } from "../fixtures/auth";
import {
  cancelActiveAmbulanceRequestsForDriver,
  createEscalatedTicket,
  createNeedsCallbackTicket,
  createOpenTicket,
  fetchTicketDetail,
  navigateToTicketsList,
  openTicketFromAlerts,
} from "../fixtures/ticket-precondition";

const EVIDENCE_DIR = path.resolve(__dirname, "../../../docs/agile/evidence/MA-005");

function evidencePath(name: string): string {
  fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
  return path.join(EVIDENCE_DIR, name);
}

test.describe("MA-005 ticket detail", () => {
  test.describe.configure({ mode: "serial" });

  let ticketT: Awaited<ReturnType<typeof createNeedsCallbackTicket>>;

  test.beforeAll(async ({ request }) => {
    ticketT = await createNeedsCallbackTicket(request);
  });

  test("[MA-005][AC-4] header and progress", async ({ page }) => {
    await loginAs(page, "medical_support");
    await expect(page).toHaveURL(/\/alerts/, { timeout: 15_000 });
    await openTicketFromAlerts(page, ticketT.ticketNo);

    await expect(page).toHaveURL(new RegExp(`/tickets/${ticketT.ticketId}$`));
    await expect(page.getByTestId("ticket-no")).toHaveText(ticketT.ticketNo);
    await expect(page.getByTestId("ticket-status")).toContainText(/needs callback/i);
    await expect(page.getByTestId("ticket-priority")).toHaveText("Priority: Normal");
    await expect(page.getByTestId("ticket-order-no")).toContainText(ticketT.orderNo);
    await expect(page.getByTestId("progress-step-1")).toHaveAttribute("data-done", "true");
    await expect(page.getByTestId("progress-step-2")).toHaveAttribute("data-done", "true");
    await expect(page.getByTestId("progress-step-3")).toHaveAttribute("data-done", "true");
    await expect(page.getByTestId("progress-step-4")).toHaveAttribute("data-done", "false");
    await expect(page.getByTestId("ticket-escalation-path")).toHaveCount(0);
    await expect(page.getByRole("link", { name: "Live alerts" })).toHaveAttribute("href", "/alerts");
    await page.screenshot({ path: evidencePath("ac4-header-progress.png"), fullPage: true });
  });

  test("[MA-005][AC-5] timeline", async ({ page, request }) => {
    const api = await fetchTicketDetail(request, ticketT.ticketId);
    await loginAs(page, "medical_support");
    await navigateToTicketsList(page);
    await page.getByRole("link", { name: ticketT.ticketNo }).click();
    await expect(page.getByTestId("ticket-detail")).toBeVisible();

    const items = page.getByTestId("timeline-item");
    await expect(items).toHaveCount(api.timeline.length);
    await expect(items.first()).toContainText(/Needs callback/i);
    const firstText = await items.first().innerText();
    expect(firstText).toMatch(/IST/);
    expect(firstText).toMatch(/Agent|System|n8n/);
    await page.screenshot({ path: evidencePath("ac5-timeline.png"), fullPage: true });
  });

  test("[MA-005][AC-6] messages", async ({ page, request }) => {
    const api = await fetchTicketDetail(request, ticketT.ticketId);
    await loginAs(page, "medical_support");
    await navigateToTicketsList(page);
    await page.getByRole("link", { name: ticketT.ticketNo }).click();

    const items = page.getByTestId("message-item");
    await expect(items).toHaveCount(api.messages.length);
    await expect(items.filter({ hasText: /Check-in sent on Telegram/i })).toHaveCount(1);
    await expect(
      items.filter({ hasText: /Customer replied: Talk to support/i }),
    ).toHaveCount(1);
    const allText = await items.allInnerTexts();
    for (const block of allText) {
      expect(block).not.toContain('{"');
      expect(block.toLowerCase()).not.toContain('"action"');
    }
    await page.screenshot({ path: evidencePath("ac6-messages.png"), fullPage: true });
  });

  test("[MA-005][AC-7] symptoms and cost", async ({ page, request }) => {
    const api = await fetchTicketDetail(request, ticketT.ticketId);
    const sum = api.costs.reduce((acc, c) => acc + Number(c.amount_inr), 0);
    const expectedTotal = `₹${(Math.round(sum * 100) / 100).toFixed(2)}`;

    await loginAs(page, "medical_support");
    await navigateToTicketsList(page);
    await page.getByRole("link", { name: ticketT.ticketNo }).click();

    await expect(page.getByTestId("symptom-item")).toContainText("feeling dizzy and sweating");
    await expect(page.getByTestId("symptom-item")).toContainText("Moderate");
    await expect(page.getByTestId("cost-total")).toHaveText(expectedTotal);
    if (api.costs.length === 0) {
      await expect(page.getByTestId("costs-empty")).toHaveText("No costs recorded yet");
      await expect(page.getByTestId("cost-total")).toHaveText("₹0.00");
    }
    await page.screenshot({ path: evidencePath("ac7-symptoms-cost.png"), fullPage: true });
  });

  test("[MA-005][AC-15] design 8.4 layout", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 900 });
    await loginAs(page, "medical_support");
    await navigateToTicketsList(page);
    await page.getByRole("link", { name: ticketT.ticketNo }).click();
    await expect(page.getByTestId("ticket-detail")).toBeVisible();

    await expect(page.getByRole("heading", { name: "Timeline" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Messages" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Actions" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Support cost" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Logged symptoms" })).toBeVisible();

    const progress = page.getByTestId("ticket-progress");
    const timelineHeading = page.getByRole("heading", { name: "Timeline" });
    const messagesHeading = page.getByRole("heading", { name: "Messages" });
    const actionsHeading = page.getByRole("heading", { name: "Actions" });

    const progressBox = await progress.boundingBox();
    const timelineBox = await timelineHeading.boundingBox();
    const messagesBox = await messagesHeading.boundingBox();
    const actionsBox = await actionsHeading.boundingBox();
    expect(progressBox).toBeTruthy();
    expect(timelineBox).toBeTruthy();
    expect(messagesBox).toBeTruthy();
    expect(actionsBox).toBeTruthy();
    if (progressBox && timelineBox) {
      expect(progressBox.y + progressBox.height).toBeLessThanOrEqual(timelineBox.y);
    }
    if (timelineBox && messagesBox && actionsBox) {
      expect(timelineBox.x).toBeLessThan(messagesBox.x);
      expect(messagesBox.x).toBeLessThan(actionsBox.x);
      expect(Math.abs(timelineBox.y - messagesBox.y)).toBeLessThanOrEqual(16);
      expect(Math.abs(messagesBox.y - actionsBox.y)).toBeLessThanOrEqual(16);
    }

    await expect(page.getByTestId("resend-checkin-btn")).toHaveText("Resend check-in");
    await expect(page.getByTestId("callback-done-btn")).toHaveText("Mark callback done");
    await expect(page.getByTestId("close-ticket-btn")).toHaveText("Close ticket");

    for (const testId of ["resend-checkin-btn", "callback-done-btn", "close-ticket-btn"] as const) {
      const box = await page.getByTestId(testId).boundingBox();
      expect(box?.height ?? 0).toBeGreaterThanOrEqual(48);
    }
    await page.screenshot({ path: evidencePath("ac15-design-8-4.png"), fullPage: true });
  });

  test("[MA-005][AC-8] AI summary with symptom", async ({ page }) => {
    test.setTimeout(240_000);
    await loginAs(page, "medical_support");
    await navigateToTicketsList(page);
    await page.getByRole("link", { name: ticketT.ticketNo }).click();

    const summaryPromise = page.waitForResponse(
      (res) =>
        res.url().includes(`/tickets/${ticketT.ticketId}/summary`) &&
        res.request().method() === "POST" &&
        res.status() === 200,
      { timeout: 180_000 },
    );

    await page.getByTestId("ticket-summary-btn").click();
    await summaryPromise;
    await expect(page.getByTestId("ticket-summary-text")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByTestId("ticket-summary-text")).not.toBeEmpty();
  });

  test("[MA-005][AC-10] resend check-in", async ({ page }) => {
    await loginAs(page, "medical_support");
    await navigateToTicketsList(page);
    await page.getByRole("link", { name: ticketT.ticketNo }).click();

    const resendPromise = page.waitForResponse(
      (res) =>
        res.url().includes("/checkin/resend") &&
        res.request().method() === "POST" &&
        res.status() === 200,
    );
    await page.getByTestId("resend-checkin-btn").click();
    const resendRes = await resendPromise;
    const body = (await resendRes.json()) as { session_code: string };
    expect(body.session_code).toMatch(/^MA-[A-Z0-9]{4}$/);
    await expect(page.getByTestId("ticket-action-msg")).toHaveText(
      new RegExp(`Check-in resent \\(code ${body.session_code.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\)`),
    );
  });

  test("[MA-005][AC-11] mark callback done", async ({ page, request }) => {
    await loginAs(page, "medical_support");
    await navigateToTicketsList(page);
    await page.getByRole("link", { name: ticketT.ticketNo }).click();

    await expect(page.getByTestId("close-ticket-btn")).toBeDisabled();
    await expect(page.getByTestId("close-ticket-reason")).toHaveText(
      "Can't close: resolve the ticket first",
    );

    const transitionPromise = page.waitForResponse(
      (res) =>
        res.url().includes(`/tickets/${ticketT.ticketId}/transition`) &&
        res.request().method() === "POST" &&
        res.status() === 200,
    );
    await page.getByTestId("callback-done-btn").click();
    const transitionReq = await transitionPromise;
    expect(transitionReq.request().postDataJSON()).toEqual({ event: "agent_resolved" });

    await expect(page.getByTestId("ticket-status")).toContainText(/resolved/i);
    await expect(page.getByTestId("timeline-item").first()).toContainText(/Resolved/i);
    await expect(page.getByTestId("callback-done-btn")).toBeDisabled();

    const openTicket = await createOpenTicket(request);
    await navigateToTicketsList(page);
    await page.getByRole("link", { name: openTicket.ticketNo }).click();
    await expect(page.getByTestId("callback-done-btn")).toBeDisabled();
    await page.screenshot({ path: evidencePath("ac11-callback-done.png"), fullPage: true });
  });

  test("[MA-005][AC-12] close ticket", async ({ page, request }) => {
    await loginAs(page, "medical_support");
    await navigateToTicketsList(page);
    await page.getByRole("link", { name: ticketT.ticketNo }).click();

    const closePromise = page.waitForResponse(
      (res) =>
        res.url().includes(`/tickets/${ticketT.ticketId}/transition`) &&
        res.request().method() === "POST" &&
        res.status() === 200,
    );
    await page.getByTestId("close-ticket-btn").click();
    const closeReq = await closePromise;
    expect(closeReq.request().postDataJSON()).toEqual({ event: "close" });

    await expect(page.getByTestId("ticket-status")).toContainText(/closed/i);
    await expect(page.getByTestId("progress-step-4")).toHaveAttribute("data-done", "true");
    await expect(page.getByTestId("close-ticket-btn")).toBeDisabled();

    const detail = await fetchTicketDetail(request, ticketT.ticketId);
    expect(detail.ticket.status).toBe("CLOSED");
    expect(detail.ticket.closed_at).toBeTruthy();
  });
});

test("[MA-005][AC-9] AI summary without symptoms", async ({ page, request }) => {
  const openN = await createOpenTicket(request, { withSymptom: false });
  await loginAs(page, "medical_support");
  await navigateToTicketsList(page);
  await page.getByRole("link", { name: openN.ticketNo }).click();

  await page.getByTestId("ticket-summary-btn").click();
  await expect(page.getByTestId("ticket-summary-msg")).toContainText(
    "No symptoms logged on this ticket yet",
    { timeout: 30_000 },
  );
  await expect(page.getByTestId("ticket-summary-text")).toHaveCount(0);
});

test("[MA-005][AC-13] book ambulance and escalation path", async ({ page, request }) => {
  await cancelActiveAmbulanceRequestsForDriver(request);
  const ticketE = await createEscalatedTicket(request);

  await loginAs(page, "medical_support");
  await navigateToTicketsList(page);
  await page.getByRole("link", { name: ticketE.ticketNo }).click();
  await expect(page.getByTestId("ticket-escalation-path")).toBeVisible();
  await expect(page.getByTestId("close-ticket-reason")).toHaveText(
    "Can't close: ambulance in progress",
  );

  const bookPromise = page.waitForResponse(
    (res) =>
      res.url().includes(`/tickets/${ticketE.ticketId}/ambulance-requests`) &&
      res.request().method() === "POST" &&
      res.status() === 200,
  );
  // MA-011 AC-12: booking now goes through the confirmation sheet.
  await page.getByTestId("book-ambulance").click();
  await expect(page.getByRole("dialog", { name: "Book ambulance" })).toBeVisible();
  await page.getByTestId("amb-verify").check();
  await page.getByTestId("amb-submit").click();
  const bookRes = await bookPromise;
  expect(bookRes.request().headers()["idempotency-key"]).toBe(`web-amb-${ticketE.ticketId}`);
  await expect(page.getByTestId("amb-assigned")).toBeVisible();
  await page.getByTestId("amb-close").click();
  await expect(page.getByRole("dialog")).toHaveCount(0);

  await expect(page.getByTestId("ticket-action-msg")).toHaveText("Ambulance requested");
  await expect(page.getByTestId("ticket-status")).toContainText(/ambulance assigned/i, {
    timeout: 20_000,
  });
  await expect(page.getByTestId("book-ambulance")).toHaveCount(0);
  await expect(page.getByTestId("escalation-step-1")).toHaveAttribute("data-done", "true");
  await expect(page.getByTestId("escalation-step-2")).toHaveAttribute("data-done", "true");
  await expect(page.getByTestId("escalation-step-3")).toHaveAttribute("data-done", "false");

  await navigateToTicketsList(page);
  await page.getByRole("link", { name: ticketE.ticketNo }).click();
  await expect(page.getByTestId("book-ambulance")).toHaveCount(0);

  const needsCallback = await createNeedsCallbackTicket(request);
  await navigateToTicketsList(page);
  await page.getByRole("link", { name: needsCallback.ticketNo }).click();
  await expect(page.getByTestId("book-ambulance")).toHaveCount(0);

  await page.screenshot({ path: evidencePath("ac13-escalated.png"), fullPage: true });
});

test("[MA-005][AC-14] permission matrix", async ({ page, request }) => {
  await loginAs(page, "customer");
  await expect(page).toHaveURL(/\/shop/, { timeout: 15_000 });
  await page.getByTestId("nav-ticket-probe").click({ force: true });
  await expect(page).toHaveURL(/\/shop/, { timeout: 15_000 });
  await expect(page.getByTestId("ticket-detail")).toHaveCount(0);

  const escalated = await createEscalatedTicket(request);
  await loginAs(page, "admin");
  await page.getByRole("link", { name: "Alerts" }).click();
  await expect(page).toHaveURL(/\/alerts/);
  await page.getByRole("link", { name: "Tickets" }).click();
  await page.getByRole("link", { name: escalated.ticketNo }).click();

  await expect(page.getByTestId("ticket-detail")).toBeVisible();
  await expect(page.getByTestId("callback-done-btn")).toBeVisible();
  await expect(page.getByTestId("ticket-summary-btn")).toBeVisible();
  await expect(page.getByTestId("book-ambulance")).toHaveCount(0);
});
import fs from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { loginAs } from "../fixtures/auth";
import {
  createDeliveredLifeSavingOrder,
  openCallScreenFromAlerts,
  startCallOnScreen,
} from "../fixtures/call-precondition";

const EVIDENCE_DIR = path.resolve(__dirname, "../../../docs/agile/evidence/MA-003");

function evidencePath(name: string): string {
  fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
  return path.join(EVIDENCE_DIR, name);
}

test.describe("MA-003 medical support call screen", () => {
  test.describe.configure({ mode: "serial" });

  test("[MA-003][AC-1] RAG symptom guidance streams cited results", async ({ page, request }) => {
    const { orderNo } = await createDeliveredLifeSavingOrder(request);
    await loginAs(page, "medical_support");
    await openCallScreenFromAlerts(page, orderNo);
    await startCallOnScreen(page);

    await page.getByTestId("symptom-input").fill("feeling dizzy and sweating");
    await page.getByTestId("symptom-severity").selectOption("moderate");

    const streamPromise = page.waitForResponse(
      (res) =>
        res.url().includes("/symptoms/stream") &&
        res.request().method() === "POST" &&
        res.status() === 200,
      { timeout: 30_000 },
    );

    await page.getByTestId("search-library-btn").click();
    const streamRes = await streamPromise;
    expect(streamRes.headers()["content-type"] ?? "").toContain("text/event-stream");

    await expect(page.getByTestId("rag-result").first()).toBeVisible({ timeout: 30_000 });
    await expect(page.getByTestId("rag-source-title").first()).not.toBeEmpty();
    await page.screenshot({ path: evidencePath("ac1-rag-results.png"), fullPage: true });
  });

  test("[MA-003][AC-2] outcome not_reachable sent on complete", async ({ page, request }) => {
    const { orderNo } = await createDeliveredLifeSavingOrder(request);
    await loginAs(page, "medical_support");
    await openCallScreenFromAlerts(page, orderNo);
    await startCallOnScreen(page);

    await expect(page.getByTestId("call-outcome")).toBeVisible();
    const options = page.getByTestId("call-outcome").locator("option");
    await expect(options).toHaveText([
      "Reached, all OK",
      "Reached, has concern",
      "Not reachable",
    ]);

    await page.getByTestId("call-outcome").selectOption("not_reachable");

    const completePromise = page.waitForRequest((req) => {
      if (!req.url().includes("/calls/") || !req.url().endsWith("/complete")) return false;
      return req.method() === "POST";
    });

    await page.getByTestId("complete-call-btn").click();
    const completeReq = await completePromise;
    const body = completeReq.postDataJSON() as { outcome: string };
    expect(body.outcome).toBe("not_reachable");
  });

  test("[MA-003][AC-3] Summary shows text after symptom logged", async ({ page, request }) => {
    test.setTimeout(240_000);
    const { orderNo } = await createDeliveredLifeSavingOrder(request);
    await loginAs(page, "medical_support");
    await openCallScreenFromAlerts(page, orderNo);
    await startCallOnScreen(page);

    await page.getByTestId("symptom-input").fill("feeling dizzy and sweating");
    await page.getByTestId("symptom-severity").selectOption("moderate");
    await page.getByTestId("search-library-btn").click();
    await expect(page.getByTestId("symptom-logged")).toBeAttached({ timeout: 30_000 });
    await expect(page.getByTestId("rag-result").first()).toBeVisible({ timeout: 30_000 });

    const summaryPromise = page.waitForResponse(
      (res) =>
        res.url().includes("/summary") &&
        res.request().method() === "POST" &&
        res.status() === 200,
      { timeout: 180_000 },
    );

    await page.getByTestId("summary-btn").click();
    const summaryRes = await summaryPromise;
    const payload = (await summaryRes.json()) as { summary: string | null };
    expect(payload.summary).toBeTruthy();

    await expect(page.getByTestId("call-summary-text")).toBeVisible({ timeout: 10_000 });
    await expect(page.getByTestId("call-summary-text")).not.toBeEmpty();
  });

  test("[MA-003][AC-4] Meta or Control+C does not complete the call", async ({ page, request }) => {
    const { orderNo } = await createDeliveredLifeSavingOrder(request);
    await loginAs(page, "medical_support");
    await openCallScreenFromAlerts(page, orderNo);
    await startCallOnScreen(page);

    const completeRequests: string[] = [];
    page.on("request", (req) => {
      if (req.method() === "POST" && req.url().includes("/calls/") && req.url().endsWith("/complete")) {
        completeRequests.push(req.url());
      }
    });

    await page.getByTestId("symptom-input").fill("selectable note for copy test");
    await page.getByTestId("symptom-input").selectText();

    await page.keyboard.press("ControlOrMeta+C");
    await page.waitForTimeout(500);

    expect(completeRequests).toHaveLength(0);
    await expect(page.getByText(/Call completed/i)).not.toBeVisible();
  });

  test("[MA-003][AC-5] customer cannot view call screen", async ({ page }) => {
    await loginAs(page, "customer");
    await expect(page).toHaveURL(/\/shop/, { timeout: 15_000 });

    // Client-side navigation only — full page reload clears in-memory session.
    await page.getByTestId("nav-calls-probe").click({ force: true });
    await expect(page).toHaveURL(/\/shop/, { timeout: 15_000 });
    await expect(page.getByTestId("call-workspace")).toHaveCount(0);
    await expect(page.getByRole("heading", { name: /Shop medicines/i })).toBeVisible();
  });
});
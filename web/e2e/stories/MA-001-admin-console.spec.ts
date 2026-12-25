import fs from "node:fs";
import path from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { loginAs } from "../fixtures/auth";

const EVIDENCE_DIR = path.resolve(__dirname, "../../../docs/agile/evidence/MA-001");

function evidencePath(name: string): string {
  fs.mkdirSync(EVIDENCE_DIR, { recursive: true });
  return path.join(EVIDENCE_DIR, name);
}

async function refreshAdmin(page: Page) {
  await page.getByRole("button", { name: /Refresh/i }).click();
}

test.describe("MA-001 admin console", () => {
  test("[MA-001][AC-1] admin login lands on /admin with Admin console heading", async ({ page }) => {
    await loginAs(page, "admin");
    await expect(page).toHaveURL(/\/admin/, { timeout: 15_000 });
    await expect(page.getByRole("heading", { name: "Admin console" })).toBeVisible();
    await page.screenshot({ path: evidencePath("ac1-admin-landing.png"), fullPage: true });
  });

  test("[MA-001][AC-2] support and customer still land on their home routes", async ({ page }) => {
    await loginAs(page, "medical_support");
    await expect(page).toHaveURL(/\/alerts/, { timeout: 15_000 });

    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page).toHaveURL(/\/login/, { timeout: 15_000 });

    await loginAs(page, "customer");
    await expect(page).toHaveURL(/\/shop/, { timeout: 15_000 });
  });

  test("[MA-001][AC-3] medical support cannot view admin console or admin API data", async ({
    page,
  }) => {
    const adminResponses: string[] = [];
    page.on("response", (res) => {
      if (res.url().includes("/api/v1/admin/") && res.status() === 200) {
        adminResponses.push(res.url());
      }
    });

    await loginAs(page, "medical_support");
    await expect(page).toHaveURL(/\/alerts/, { timeout: 15_000 });

    await page.getByTestId("nav-admin").click();
    await expect(page).toHaveURL(/\/alerts/, { timeout: 15_000 });
    await expect(page.getByRole("heading", { name: "Admin console" })).not.toBeVisible();
    expect(adminResponses, "admin APIs should not return 200 to support").toHaveLength(0);
  });

  test("[MA-001][AC-4] sync logs show level workflow message without undefined", async ({ page }) => {
    const syncResponse = page.waitForResponse(
      (res) => res.url().includes("/api/v1/admin/sync-logs") && res.request().method() === "GET",
      { timeout: 20_000 },
    );

    await loginAs(page, "admin");
    await expect(page).toHaveURL(/\/admin/, { timeout: 15_000 });
    const syncRes = await syncResponse;

    await page.getByTestId("admin-tab-sync").click();
    await expect(page.getByTestId("admin-panel-sync")).toBeVisible();

    const bodyText = await page.locator("main").innerText();
    expect(bodyText.toLowerCase()).not.toContain("undefined");

    const logs = (await syncRes.json()) as {
      logs: Array<{ id: number; level: string; workflow: string | null; message: string | null }>;
    };
    for (const log of logs.logs.slice(0, 10)) {
      await expect(page.getByTestId(`sync-level-${log.id}`)).toBeVisible();
      await expect(page.getByTestId(`sync-workflow-${log.id}`)).toBeVisible();
      await expect(page.getByTestId(`sync-message-${log.id}`)).toBeVisible();
      if (log.level) {
        await expect(page.getByTestId(`sync-level-${log.id}`)).toContainText(log.level);
      }
      if (log.message) {
        await expect(page.getByTestId(`sync-message-${log.id}`)).toContainText(log.message);
      }
    }

    await page.screenshot({ path: evidencePath("ac4-sync-logs.png"), fullPage: true });
  });

  test("[MA-001][AC-5] edit roles save restore and block self admin removal", async ({ page }) => {
    await loginAs(page, "admin");
    await expect(page).toHaveURL(/\/admin/, { timeout: 15_000 });
    await expect(page.getByTestId("admin-panel-users")).toBeVisible({ timeout: 15_000 });

    await expect(page.getByTestId("admin-user-row-support@demo")).toBeVisible();

    await page.getByTestId("admin-edit-roles-support@demo").click();
    await expect(page.getByTestId("roles-drawer")).toBeVisible();
    await page.getByTestId("role-checkbox-rider").check();
    await page.getByTestId("roles-save").click();
    await expect(page.getByTestId("roles-drawer")).not.toBeVisible({ timeout: 15_000 });

    await refreshAdmin(page);
    await expect(page.getByTestId("admin-user-roles-support@demo")).toContainText(/rider/i);

    await page.getByTestId("admin-edit-roles-support@demo").click();
    await page.getByTestId("role-checkbox-rider").uncheck();
    await page.getByTestId("roles-save").click();
    await expect(page.getByTestId("roles-drawer")).not.toBeVisible({ timeout: 15_000 });
    await refreshAdmin(page);
    await expect(page.getByTestId("admin-user-roles-support@demo")).not.toContainText(/rider/i);
    await expect(page.getByTestId("admin-user-roles-support@demo")).toContainText(/medical support/i);

    await page.getByTestId("admin-edit-roles-admin@demo").click();
    await page.getByTestId("role-checkbox-admin").uncheck();
    await page.getByTestId("roles-save").click();
    await expect(page.getByTestId("roles-error")).toBeVisible();
    await expect(page.getByTestId("roles-error")).toContainText(/cannot remove admin from yourself/i);
  });

  test("[MA-001][AC-6] admin tabs visible and reprocess calls API", async ({ page }) => {
    await loginAs(page, "admin");
    await expect(page).toHaveURL(/\/admin/, { timeout: 15_000 });

    for (const tab of ["users", "medicines", "library", "sync"]) {
      const label =
        tab === "users"
          ? "Users and roles"
          : tab === "medicines"
            ? "Medicines"
            : tab === "library"
              ? "Library"
              : "Sync logs";
      await expect(page.getByTestId(`admin-tab-${tab}`)).toHaveText(label);
    }

    await page.screenshot({ path: evidencePath("ac6-admin-tabs.png"), fullPage: true });

    await page.getByTestId("admin-tab-sync").click();
    const reprocessBtn = page.locator('[data-testid^="sync-reprocess-"]').first();
    if (await reprocessBtn.count()) {
      const testId = await reprocessBtn.getAttribute("data-testid");
      const logId = testId?.replace("sync-reprocess-", "");
      const reprocessCall = page.waitForResponse(
        (res) =>
          res.url().includes(`/api/v1/admin/sync-logs/${logId}/reprocess`) &&
          res.request().method() === "POST",
        { timeout: 20_000 },
      );
      await reprocessBtn.click();
      const res = await reprocessCall;
      expect(
        [200, 409, 422].includes(res.status()),
        `reprocess should return handled status, got ${res.status()}`,
      ).toBeTruthy();
    }
  });
});
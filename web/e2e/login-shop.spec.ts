import { expect, test } from "@playwright/test";

test("customer login and place insulin order", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("login-email").fill("customer1@no-email.invalid");
  await page.getByTestId("login-password").fill("demo-password");
  await page.getByTestId("login-submit").click();
  await expect(page).toHaveURL(/\/shop/, { timeout: 15_000 });
  await expect(page.getByTestId("wallet-balance")).toContainText("₹");
  await page.locator('[data-testid="medicine-card"][data-sku="INS-GLA-100"]').getByTestId("add-to-cart").click();
  await page.getByTestId("place-order").click();
  await expect(page.getByTestId("order-placed")).toBeVisible({ timeout: 20_000 });
});
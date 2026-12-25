import { expect, test } from "@playwright/test";

test("customer places order and admin sees live alert", async ({ browser }) => {
  const customer = await browser.newPage();
  await customer.goto("/login");
  await customer.getByTestId("login-email").fill("customer1@no-email.invalid");
  await customer.getByTestId("login-password").fill("demo-password");
  await customer.getByTestId("login-submit").click();
  await expect(customer).toHaveURL(/\/shop/, { timeout: 15_000 });

  await customer
    .locator('[data-testid="medicine-card"][data-sku="INS-GLA-100"]')
    .getByTestId("add-to-cart")
    .click();
  await customer.getByTestId("place-order").click();
  const placed = customer.getByTestId("order-placed");
  await expect(placed).toBeVisible({ timeout: 20_000 });
  const placedText = await placed.textContent();
  const match = placedText?.match(/BLK-[A-Z0-9-]+/);
  expect(match).toBeTruthy();
  const orderNo = match![0];
  await customer.close();

  const admin = await browser.newPage();
  await admin.goto("/login");
  await admin.getByTestId("login-email").fill("admin@demo");
  await admin.getByTestId("login-password").fill("demo-password");
  await admin.getByTestId("login-submit").click();
  await expect(admin).toHaveURL(/\/admin/, { timeout: 15_000 });
  await admin.getByTestId("nav-alerts").click();
  await expect(admin).toHaveURL(/\/alerts/, { timeout: 15_000 });
  await expect(admin.getByTestId(`alert-order-${orderNo}`)).toBeVisible({ timeout: 20_000 });
  await admin.close();
});
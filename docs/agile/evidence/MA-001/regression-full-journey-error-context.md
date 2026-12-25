# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: full-journey.spec.ts >> customer places order and admin sees live alert
- Location: e2e/full-journey.spec.ts:3:1

# Error details

```
Error: expect(locator).toBeVisible() failed

Locator: getByTestId('order-placed')
Expected: visible
Timeout: 20000ms
Error: element(s) not found

Call log:
  - Expect "toBeVisible" getByTestId('order-placed') with timeout 20000ms
  - waiting for getByTestId('order-placed')

```

```yaml
- alert
- text: Demo only. In an emergency call 112.
- banner:
  - heading "Shop" [level=1]
  - link "Admin":
    - /url: /admin
  - button "Refresh"
  - text: customer1@no-email.invalid
  - button "Sign out"
- main:
  - paragraph: "Wallet: ₹101"
  - link "My orders":
    - /url: /orders
  - link "Area feed":
    - /url: /feed
  - article:
    - heading "Life-saving INS-GLA-100" [level=2]
    - paragraph: INS-GLA-100
    - paragraph: ₹899
    - paragraph: Life-saving medicine
    - text: Quantity
    - spinbutton "Quantity": "1"
    - button "Place order"
  - paragraph: Need ₹899.00 but wallet has ₹101.00 (ref 6ec2e524a183)
- contentinfo: Demo only. In an emergency call 112.
```

# Test source

```ts
  1  | import { expect, test } from "@playwright/test";
  2  | 
  3  | test("customer places order and admin sees live alert", async ({ browser }) => {
  4  |   const customer = await browser.newPage();
  5  |   await customer.goto("/login");
  6  |   await customer.getByTestId("login-email").fill("customer1@no-email.invalid");
  7  |   await customer.getByTestId("login-password").fill("demo-password");
  8  |   await customer.getByTestId("login-submit").click();
  9  |   await expect(customer).toHaveURL(/\/shop/, { timeout: 15_000 });
  10 | 
  11 |   await customer.getByTestId("place-order").click();
  12 |   const placed = customer.getByTestId("order-placed");
> 13 |   await expect(placed).toBeVisible({ timeout: 20_000 });
     |                        ^ Error: expect(locator).toBeVisible() failed
  14 |   const placedText = await placed.textContent();
  15 |   const match = placedText?.match(/BLK-[A-Z0-9-]+/);
  16 |   expect(match).toBeTruthy();
  17 |   const orderNo = match![0];
  18 |   await customer.close();
  19 | 
  20 |   const admin = await browser.newPage();
  21 |   await admin.goto("/login");
  22 |   await admin.getByTestId("login-email").fill("admin@demo");
  23 |   await admin.getByTestId("login-password").fill("demo-password");
  24 |   await admin.getByTestId("login-submit").click();
  25 |   await expect(admin).toHaveURL(/\/admin/, { timeout: 15_000 });
  26 |   await admin.getByTestId("nav-alerts").click();
  27 |   await expect(admin).toHaveURL(/\/alerts/, { timeout: 15_000 });
  28 |   await expect(admin.getByTestId(`alert-order-${orderNo}`)).toBeVisible({ timeout: 20_000 });
  29 |   await admin.close();
  30 | });
```
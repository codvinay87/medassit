# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: login-shop.spec.ts >> customer login and place insulin order
- Location: e2e/login-shop.spec.ts:3:1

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
  - paragraph: Need ₹899.00 but wallet has ₹101.00 (ref 162b7d5c00aa)
- contentinfo: Demo only. In an emergency call 112.
```

# Test source

```ts
  1  | import { expect, test } from "@playwright/test";
  2  | 
  3  | test("customer login and place insulin order", async ({ page }) => {
  4  |   await page.goto("/login");
  5  |   await page.getByTestId("login-email").fill("customer1@no-email.invalid");
  6  |   await page.getByTestId("login-password").fill("demo-password");
  7  |   await page.getByTestId("login-submit").click();
  8  |   await expect(page).toHaveURL(/\/shop/, { timeout: 15_000 });
  9  |   await expect(page.getByTestId("wallet-balance")).toContainText("₹");
  10 |   await page.getByTestId("place-order").click();
> 11 |   await expect(page.getByTestId("order-placed")).toBeVisible({ timeout: 20_000 });
     |                                                  ^ Error: expect(locator).toBeVisible() failed
  12 | });
```
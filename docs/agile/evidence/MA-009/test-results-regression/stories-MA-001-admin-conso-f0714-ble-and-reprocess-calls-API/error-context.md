# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: stories/MA-001-admin-console.spec.ts >> MA-001 admin console >> [MA-001][AC-6] admin tabs visible and reprocess calls API
- Location: e2e/stories/MA-001-admin-console.spec.ts:120:3

# Error details

```
Error: reprocess should succeed or return handled status

expect(received).toBeTruthy()

Received: false
```

# Page snapshot

```yaml
- generic [ref=e1]:
  - generic [ref=e6] [cursor=pointer]:
    - button "Open Next.js Dev Tools" [ref=e7]
    - generic [ref=e11]:
      - button "Open issues overlay" [ref=e12]:
        - generic [ref=e13]:
          - generic [aria-hidden] [ref=e14]: "0"
          - generic [ref=e15]: "1"
        - generic [ref=e16]: Issue
      - button "Collapse issues badge" [ref=e17]
  - alert [ref=e20]
  - generic [ref=e21]:
    - generic [ref=e22]: Demo only. In an emergency call 112.
    - banner [ref=e23]:
      - heading "Admin console" [level=1] [ref=e24]
      - generic [ref=e25]:
        - link "Alerts" [ref=e26] [cursor=pointer]:
          - /url: /alerts
        - link "Shop" [ref=e27] [cursor=pointer]:
          - /url: /shop
        - link "Admin" [ref=e28] [cursor=pointer]:
          - /url: ""
        - link [aria-hidden] [ref=e29] [cursor=pointer]:
          - /url: /calls/00000000-0000-0000-0000-000000000001
          - text: Calls route probe
        - link [aria-hidden] [ref=e30] [cursor=pointer]:
          - /url: /tickets/00000000-0000-0000-0000-000000000001
          - text: Tickets route probe
        - button "Refresh" [ref=e31] [cursor=pointer]
        - generic [ref=e32]: admin@demo
        - button "Sign out" [ref=e33] [cursor=pointer]
    - main [ref=e34]:
      - navigation "Admin sections" [ref=e35]:
        - button "Users and roles" [ref=e36] [cursor=pointer]
        - button "Medicines" [ref=e37] [cursor=pointer]
        - button "Library" [ref=e38] [cursor=pointer]
        - button "Sync logs" [ref=e39] [cursor=pointer]
      - table [ref=e43]:
        - rowgroup [ref=e44]:
          - row [ref=e45]:
            - columnheader "Level" [ref=e46]
            - columnheader "Workflow / Node" [ref=e47]
            - columnheader "Message" [ref=e48]
            - columnheader "Time (IST)" [ref=e49]
            - columnheader "Action" [ref=e50]
        - rowgroup [ref=e51]:
          - row [ref=e52]:
            - cell "ERROR" [ref=e53]
            - cell "WF3 Sheets live-status mirror / Upsert Sheet Row" [ref=e54]
            - cell "The connection to the server was closed unexpectedly, perhaps it is offline. You can retry the request immediately or wait and retry later." [ref=e55]
            - cell "9:10 am IST" [ref=e56]
            - cell [ref=e57]:
              - button "Reprocess" [active] [ref=e58] [cursor=pointer]
          - row [ref=e59]:
            - cell "ERROR" [ref=e60]
            - cell "WF3 Sheets live-status mirror / Upsert Sheet Row" [ref=e61]
            - cell "The connection to the server was closed unexpectedly, perhaps it is offline. You can retry the request immediately or wait and retry later." [ref=e62]
            - cell "5:20 am IST" [ref=e63]
            - cell [ref=e64]:
              - button "Reprocess" [ref=e65] [cursor=pointer]
    - contentinfo [ref=e66]: Demo only. In an emergency call 112.
```

# Test source

```ts
  51  |     await expect(page.getByRole("heading", { name: "Admin console" })).not.toBeVisible();
  52  |     expect(adminResponses, "admin APIs should not return 200 to support").toHaveLength(0);
  53  |   });
  54  | 
  55  |   test("[MA-001][AC-4] sync logs show level workflow message without undefined", async ({ page }) => {
  56  |     const syncResponse = page.waitForResponse(
  57  |       (res) => res.url().includes("/api/v1/admin/sync-logs") && res.request().method() === "GET",
  58  |       { timeout: 20_000 },
  59  |     );
  60  | 
  61  |     await loginAs(page, "admin");
  62  |     await expect(page).toHaveURL(/\/admin/, { timeout: 15_000 });
  63  |     const syncRes = await syncResponse;
  64  | 
  65  |     await page.getByTestId("admin-tab-sync").click();
  66  |     await expect(page.getByTestId("admin-panel-sync")).toBeVisible();
  67  | 
  68  |     const bodyText = await page.locator("main").innerText();
  69  |     expect(bodyText.toLowerCase()).not.toContain("undefined");
  70  | 
  71  |     const logs = (await syncRes.json()) as {
  72  |       logs: Array<{ id: number; level: string; workflow: string | null; message: string | null }>;
  73  |     };
  74  |     for (const log of logs.logs.slice(0, 10)) {
  75  |       await expect(page.getByTestId(`sync-level-${log.id}`)).toBeVisible();
  76  |       await expect(page.getByTestId(`sync-workflow-${log.id}`)).toBeVisible();
  77  |       await expect(page.getByTestId(`sync-message-${log.id}`)).toBeVisible();
  78  |       if (log.level) {
  79  |         await expect(page.getByTestId(`sync-level-${log.id}`)).toContainText(log.level);
  80  |       }
  81  |       if (log.message) {
  82  |         await expect(page.getByTestId(`sync-message-${log.id}`)).toContainText(log.message);
  83  |       }
  84  |     }
  85  | 
  86  |     await page.screenshot({ path: evidencePath("ac4-sync-logs.png"), fullPage: true });
  87  |   });
  88  | 
  89  |   test("[MA-001][AC-5] edit roles save restore and block self admin removal", async ({ page }) => {
  90  |     await loginAs(page, "admin");
  91  |     await expect(page).toHaveURL(/\/admin/, { timeout: 15_000 });
  92  |     await expect(page.getByTestId("admin-panel-users")).toBeVisible({ timeout: 15_000 });
  93  | 
  94  |     await expect(page.getByTestId("admin-user-row-support@demo")).toBeVisible();
  95  | 
  96  |     await page.getByTestId("admin-edit-roles-support@demo").click();
  97  |     await expect(page.getByTestId("roles-drawer")).toBeVisible();
  98  |     await page.getByTestId("role-checkbox-rider").check();
  99  |     await page.getByTestId("roles-save").click();
  100 |     await expect(page.getByTestId("roles-drawer")).not.toBeVisible({ timeout: 15_000 });
  101 | 
  102 |     await refreshAdmin(page);
  103 |     await expect(page.getByTestId("admin-user-roles-support@demo")).toContainText(/rider/i);
  104 | 
  105 |     await page.getByTestId("admin-edit-roles-support@demo").click();
  106 |     await page.getByTestId("role-checkbox-rider").uncheck();
  107 |     await page.getByTestId("roles-save").click();
  108 |     await expect(page.getByTestId("roles-drawer")).not.toBeVisible({ timeout: 15_000 });
  109 |     await refreshAdmin(page);
  110 |     await expect(page.getByTestId("admin-user-roles-support@demo")).not.toContainText(/rider/i);
  111 |     await expect(page.getByTestId("admin-user-roles-support@demo")).toContainText(/medical support/i);
  112 | 
  113 |     await page.getByTestId("admin-edit-roles-admin@demo").click();
  114 |     await page.getByTestId("role-checkbox-admin").uncheck();
  115 |     await page.getByTestId("roles-save").click();
  116 |     await expect(page.getByTestId("roles-error")).toBeVisible();
  117 |     await expect(page.getByTestId("roles-error")).toContainText(/cannot remove admin from yourself/i);
  118 |   });
  119 | 
  120 |   test("[MA-001][AC-6] admin tabs visible and reprocess calls API", async ({ page }) => {
  121 |     await loginAs(page, "admin");
  122 |     await expect(page).toHaveURL(/\/admin/, { timeout: 15_000 });
  123 | 
  124 |     for (const tab of ["users", "medicines", "library", "sync"]) {
  125 |       const label =
  126 |         tab === "users"
  127 |           ? "Users and roles"
  128 |           : tab === "medicines"
  129 |             ? "Medicines"
  130 |             : tab === "library"
  131 |               ? "Library"
  132 |               : "Sync logs";
  133 |       await expect(page.getByTestId(`admin-tab-${tab}`)).toHaveText(label);
  134 |     }
  135 | 
  136 |     await page.screenshot({ path: evidencePath("ac6-admin-tabs.png"), fullPage: true });
  137 | 
  138 |     await page.getByTestId("admin-tab-sync").click();
  139 |     const reprocessBtn = page.locator('[data-testid^="sync-reprocess-"]').first();
  140 |     if (await reprocessBtn.count()) {
  141 |       const testId = await reprocessBtn.getAttribute("data-testid");
  142 |       const logId = testId?.replace("sync-reprocess-", "");
  143 |       const reprocessCall = page.waitForResponse(
  144 |         (res) =>
  145 |           res.url().includes(`/api/v1/admin/sync-logs/${logId}/reprocess`) &&
  146 |           res.request().method() === "POST",
  147 |         { timeout: 20_000 },
  148 |       );
  149 |       await reprocessBtn.click();
  150 |       const res = await reprocessCall;
> 151 |       expect(res.ok(), "reprocess should succeed or return handled status").toBeTruthy();
      |                                                                             ^ Error: reprocess should succeed or return handled status
  152 |     }
  153 |   });
  154 | });
```
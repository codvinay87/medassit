# Verdict MA-001

Verified: 2026-12-21 ~00:08 IST by qa-playwright  
App baseURL: `http://localhost:3000` (from `web/playwright.config.ts`)  
Command: `cd web && CI=1 npx playwright test --headed --workers 1 -g "MA-001" --output ../docs/agile/evidence/MA-001/test-results --trace on`  
Regression: `cd web && CI=1 npx playwright test --headed --workers 1 e2e/login-shop.spec.ts e2e/full-journey.spec.ts`

| AC | Result | Evidence | Observed |
|---|---|---|---|
| AC-1 | PASS | docs/agile/evidence/MA-001/ac1-admin-landing.png, docs/agile/evidence/MA-001/test-results/stories-MA-001-admin-conso-2be29--with-Admin-console-heading/trace.zip | After `admin@demo` login, URL was `/admin` and heading “Admin console” was visible. |
| AC-2 | PASS | docs/agile/evidence/MA-001/test-results/stories-MA-001-admin-conso-6b5ee-l-land-on-their-home-routes/trace.zip | `support@demo` landed on `/alerts`; `customer1@no-email.invalid` landed on `/shop`. |
| AC-3 | PASS | docs/agile/evidence/MA-001/test-results/stories-MA-001-admin-conso-76b86-n-console-or-admin-API-data/trace.zip | Medical support opening Admin via nav stayed on `/alerts`; no Admin console heading; no `/api/v1/admin/*` responses with HTTP 200. |
| AC-4 | PASS | docs/agile/evidence/MA-001/ac4-sync-logs.png, docs/agile/evidence/MA-001/test-results/stories-MA-001-admin-conso-a9eb8-w-message-without-undefined/trace.zip | Sync logs tab showed `level`, `workflow`, and `message` per API rows; page text did not contain “undefined”. |
| AC-5 | PASS | docs/agile/evidence/MA-001/test-results/stories-MA-001-admin-conso-764ae-nd-block-self-admin-removal/trace.zip | Edited roles for support user (add/remove rider), list refreshed correctly; removing own admin role showed plain-English error on save. |
| AC-6 | PASS | docs/agile/evidence/MA-001/ac6-admin-tabs.png, docs/agile/evidence/MA-001/test-results/stories-MA-001-admin-conso-f0714-ble-and-reprocess-calls-API/trace.zip | Tabs Users and roles, Medicines, Library, Sync logs visible per `8.6_admin_console`; Reprocess on a sync row issued `POST /api/v1/admin/sync-logs/{id}/reprocess`. |

REGRESSIONS: none — `e2e/login-shop.spec.ts` and `e2e/full-journey.spec.ts` both passed (see docs/agile/evidence/MA-001/regression-reverify-run.txt). Demo wallet reset via `global-setup.ts` (`medassist-db-1` / `medassistcopy-db-1`) allowed order placement in shop flows.

VERDICT: PASS
# Verdict MA-002

Verified: 2026-12-21 ~00:40 IST by qa-playwright (re-verification after round 1 fixes)

**Story command:** `cd web && CI=1 npx playwright test --headed --workers 1 -g "MA-002" --output ../docs/agile/evidence/MA-002/test-results --trace on --reporter=html,list`

**Regression (DoD):** `cd web && CI=1 npx playwright test --headed --workers 1 e2e/login-shop.spec.ts e2e/full-journey.spec.ts`

| AC | Result | Evidence | Observed |
|---|---|---|---|
| AC-1 | PASS | docs/agile/evidence/MA-002/ac1-shop.png, docs/agile/evidence/MA-002/test-results/stories-MA-002-shop-catalo-ba8db-s-with-8-life-saving-badges/trace.zip | Customer logged in on `/shop`; GET /api/v1/catalog returned 30 items; 30 `medicine-card` elements with API SKUs; 8 `life-saving-badge` elements; no 5xx responses; zero browser console errors (favicon 404 no longer present). |
| AC-2 | PASS | docs/agile/evidence/MA-002/ac2-orders.png, docs/agile/evidence/MA-002/test-results/stories-MA-002-shop-catalo-4dcaa-t-price-and-shows-in-orders/trace.zip | Added life-saving INS-GLA-100 (under ₹1,000); POST /api/v1/orders succeeded; `wallet-balance` decreased by exactly the card `data-price-paise`; new order number visible on `/orders` via in-app "My orders" link. |
| AC-3 | PASS | docs/agile/evidence/MA-002/test-results/stories-MA-002-shop-catalo-8fc5f-r-SKU-and-clears-back-to-30/trace.zip | Search "insulin" showed at least one matching card (including INS-GLA-100) and fewer than 30; clearing the search restored 30 cards. |
| AC-4 | PASS | docs/agile/evidence/MA-002/test-results/stories-MA-002-shop-catalo-f6365--customer-shop-route-guard-/trace.zip | Signed in as `rider1@demo`; attempting shop stayed on `/rider` with no medicine cards and no customer shop heading. |

REGRESSIONS: none — `e2e/login-shop.spec.ts` and `e2e/full-journey.spec.ts` both passed (see docs/agile/evidence/MA-002/regression-run.txt).

VERDICT: PASS
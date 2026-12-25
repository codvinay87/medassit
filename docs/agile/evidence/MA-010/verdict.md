# Verdict MA-010
Verified: 2026-12-21 evening IST by qa-playwright
Command: cd web && npx playwright test --headed --workers 1 -g "MA-010"  (second run added --reporter=list,html --trace=on to capture report and traces)
Setup: API in docker (medassistcopy-api-1) with SUPABASE_DB_URL -> host.docker.internal:54322; local Supabase running. pytest run from host with TEST_DATABASE_URL pointed at the docker `medassist` DB (so customer1's id matches the API) and SUPABASE_DB_URL at 127.0.0.1:54322. A first pytest attempt using the .env test DB password failed with auth errors (setup errors, not product failures); it was overwritten by the passing run.

| AC | Result | Evidence | Observed |
|---|---|---|---|
| AC-1 | PASS | docs/agile/evidence/MA-010/ac1-tabs.png, playwright-report/index.html | `[MA-010][AC-1]` passed: three tabs are at least 48x48 and each click got 200 for its feed tab. |
| AC-2 | PASS | docs/agile/evidence/MA-010/ac2-save-buttons.png | `[MA-010][AC-2]` passed: every Save button is at least 48x48 and at least one exists. |
| AC-3 | PASS | playwright-report/index.html, test-results/*AC-3*/trace.zip (no screenshot required) | `[MA-010][AC-3]` passed: save returns 200, button shows "Saved" / "Remove saved post" at 48x48+, Saved tab lists it, unsave returns 200 and restores "Save post". |
| AC-4 | PASS | playwright-report/index.html, test-results/*AC-4*/trace.zip | `[MA-010][AC-4]` passed: one tablist "Feed filter", three tabs, one aria-selected, selection moves on "new", "Save post" button found by role. |
| AC-5 | PASS | docs/agile/evidence/MA-010/pytest.txt | `tests/test_feed.py`: 6 passed, 0 skipped (includes `test_feed_requires_customer_role`: support gets 403). |

Notes: the Playwright config does not record video and the CLI has no video flag, so there is no video.webm. Traces and the HTML report exist instead.

REGRESSIONS: none (e2e/login-shop.spec.ts and e2e/full-journey.spec.ts: 2 passed)
VERDICT: PASS

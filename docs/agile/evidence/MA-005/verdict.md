# Verdict MA-005
Verified: 2026-12-21 ~03:10 IST by qa-playwright

Commands:
- `cd backend && pytest tests/test_ma_005_ticket_detail.py` (medassist_test on 127.0.0.1:5433)
- `cd web && CI=1 npx playwright test --headed --workers 1 -g "MA-005" --trace on`
- Regression: `cd web && CI=1 npx playwright test --headed --workers 1 -g "MA-003"`
- Full backend: `cd backend && pytest tests -q` (isolated medassist_test + local Supabase URLs)

| AC | Result | Evidence | Observed |
|---|---|---|---|
| AC-1 | PASS | docs/agile/evidence/MA-005/pytest.txt | GET detail returns symptoms array with moderate symptom text; 200 with ticket, timeline, messages, costs. |
| AC-2 | PASS | docs/agile/evidence/MA-005/pytest.txt | 401/403/404 envelopes with error codes as specified. |
| AC-3 | PASS | docs/agile/evidence/MA-005/api-db-checks.txt, pytest.txt | Resend 200, one checkin + one outbox row, status unchanged, closed 409, customer 403, log line present. |
| AC-4 | PASS | docs/agile/evidence/MA-005/ac4-header-progress.png, playwright-ma005-run.txt | Header, progress steps, no escalation path, Live alerts link. |
| AC-5 | PASS | docs/agile/evidence/MA-005/ac5-timeline.png | Timeline row count matches API; newest first with IST and actors. |
| AC-6 | PASS | docs/agile/evidence/MA-005/ac6-messages.png | Outbound/inbound labels; no raw JSON in message rows. |
| AC-7 | PASS | docs/agile/evidence/MA-005/ac7-symptoms-cost.png | Symptom text and Moderate label; cost total matches API sum. |
| AC-8 | FAIL | docs/agile/evidence/MA-005/test-results/stories-MA-005-ticket-deta-459bc-C-8-AI-summary-with-symptom/trace.zip | After clicking Generate summary, POST `/tickets/{id}/summary` did not return HTTP 200 within 180s (Playwright timeout). |
| AC-9 | PASS | docs/agile/evidence/MA-005/playwright-ma005-run.txt | No-symptom ticket shows expected message; summary text hidden. |
| AC-10 | FAIL | docs/agile/evidence/MA-005/playwright-ma005-run.txt | Not executed: serial describe stopped after AC-8 failure. |
| AC-11 | FAIL | docs/agile/evidence/MA-005/playwright-ma005-run.txt | Not executed: serial describe stopped after AC-8 failure. |
| AC-12 | FAIL | docs/agile/evidence/MA-005/playwright-ma005-run.txt | Not executed: serial describe stopped after AC-8 failure. |
| AC-13 | PASS | docs/agile/evidence/MA-005/ac13-escalated.png | Escalation path, book ambulance flow, status AMBULANCE ASSIGNED after refetch. |
| AC-14 | PASS | docs/agile/evidence/MA-005/playwright-ma005-run.txt | Customer redirected from ticket probe; admin sees detail without book ambulance. |
| AC-15 | PASS | docs/agile/evidence/MA-005/ac15-design-8-4.png | Required headings and layout checks passed; button labels and min height 48px. |
| AC-16 | FAIL | docs/agile/evidence/MA-005/regression-run.txt, pytest-full-suite.txt | Backend: 114 passed. Playwright MA-003: AC-1 failed (symptom stream response timeout 30s); 4 tests did not run. |

REGRESSIONS: MA-003 Playwright `[MA-003][AC-1]` failed (symptoms/stream response timeout against localhost:8000). MA-005 serial block left AC-10–AC-12 unrun.

VERDICT: FAIL
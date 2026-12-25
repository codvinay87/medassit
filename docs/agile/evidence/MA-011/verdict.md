# Verdict MA-011
Verified: 21 Dec 2026, 20:23-20:35 IST by qa-playwright (independent fresh run; no code edited)
Commands:
- `cd backend && pytest tests/test_ma_011_role_api_fields.py -v` and `pytest tests ../supabase/tests/test_import_feed.py -q` (test DB on docker Postgres :5433, local Supabase :54322, MCP_DATABASE_URL) -> `pytest.txt`: 2 passed, then 148 passed, 0 failed.
- `cd web && npx playwright test --headed --workers 1 -g "MA-011"` (html + trace + video + screenshot on) -> `playwright-run.txt`: 12 passed (exit 0).
- `cd web && npx playwright test --headed --workers 1 -g "MA-003|MA-005"` -> `regression-run.txt`: 17 passed (exit 0).
- API on :8000 healthy (rebuilt container); web started by Playwright (`next dev`).

Note: the repo's default `web/playwright.config.ts` has no trace/video/HTML settings, so QA used a throw-away config (deleted afterwards) that wraps it and turns those on. No spec or app file was changed.

| AC | Result | Evidence | Observed |
|---|---|---|---|
| AC-1 | PASS | `ac1-booking-sheet.png`, `playwright-report/` | Sheet opens as aria-modal dialog "Book ambulance" with no POST; shows ticket no., customer details, the 3 reasons, 112 text; submit disabled until the verify box is ticked; "Back to" closes with no booking. |
| AC-2 | PASS | `ac2-booking-assigned.png` | POST sent with `Idempotency-Key: web-amb-{id}`, 200; pending text, "Nearest driver assigned automatically" with km, four steps with only "Assigned" active; ticket reads AMBULANCE ASSIGNED. |
| AC-3 | PASS | `ac3-driver-assigned.png` | Driver page shows "Reach here", address, km, ticket no., "Start session"; en_route POST 200, pill "En route… arriving", button disabled; all buttons >= 48 px. |
| AC-4 | PASS | `ac4-driver-completed.png` | Page auto-refetched to "Arrived" / "Handed over"; confirm shown without POST, Cancel hides it, handed_over 200, "Session completed", past-jobs row, ticket AMBULANCE_COMPLETED. |
| AC-5 | PASS | `ac5-rider.png` | Title, red-border priority card with mono order no., badge, Area and Pickup DS-SAKET-01, Standard badge, no medicine names, buttons >= 48 px. |
| AC-6 | PASS | `test-results/` (trace, video) | Picked up -> "Picked up ✓"; first Delivered tap sends nothing ("Tap to confirm"), second sends delivered 200; priority toast shown, none for standard (two tests). |
| AC-7 | PASS | `ac7-store.png` | Header store code, Open/Priority chips match API, four columns with counts, priority first with red border and badge, items and relative time, Packing = 0, buttons >= 48 px. |
| AC-8 | PASS | `test-results/` (trace, video) | packed 200 -> Ready for rider; handed_to_rider 200 -> Handed over with no button; counts update. |
| AC-9 | PASS | `pytest.txt` (`test_ma_011_additive_fields` PASSED; also Playwright AC-9) | New fields `has_life_saving`, `area_name`, `item_count`, `store_code` present with correct types; old fields retained. |
| AC-10 | PASS | `pytest.txt` (`test_ma_011_role_api_403_matrix` PASSED; also Playwright AC-10) | All five cross-role calls return 403 FORBIDDEN. |
| AC-11 | PASS | `test-results/` (trace, video) | Customer lands on /shop and support on /alerts for each probe; no driver button, rider title or store columns rendered. |
| AC-12 | PASS | `regression-run.txt`, `pytest.txt` | MA-003 (5) + MA-005 (12) all pass; MA-005 AC-13 goes through the booking sheet and still asserts the POST, the Idempotency-Key header and "AMBULANCE ASSIGNED". Full backend suite 148 passed. |

REGRESSIONS: none
VERDICT: PASS

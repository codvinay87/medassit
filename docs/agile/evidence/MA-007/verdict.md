# MA-007 verdict (QA, backend-only)

Run: 2026-12-21, medassist_test DB (port 5433), MCP user mcp_user, local Supabase 54322 defaults. No code edited.

| AC | Result | Evidence | Observed |
|---|---|---|---|
| AC-1 | PASS | pytest-qa.txt | `test_ma_007_malformed_payload_is_422` ran all 6 cases (a–f): each returned 422, `REPROCESS_PAYLOAD_INVALID`, plain-English message with no KeyError/JSONDecodeError/NoResultFound/Traceback. |
| AC-2 | PASS | pytest-qa.txt, api-db-checks.txt | Test passed: row stays FAILED with error `REPROCESS_PAYLOAD_INVALID`, 0 orders, sync_log still present, second call is 422 (not 409). SQL file shows the same (FAILED/REPROCESS_PAYLOAD_INVALID, 0 orders, sync_log rows linked). |
| AC-3 | PASS | pytest-qa.txt | `test_ma_007_failure_is_logged_in_plain_english` passed: ERROR `WEBHOOK_REPROCESS_FAILED` captured by caplog. |
| AC-4 | PASS | pytest-qa.txt | `test_ma_007_reprocess_is_admin_only` passed: support 403 FORBIDDEN, no token 401, row unchanged (FAILED / simulated_failure). |
| AC-5 | PASS | pytest-qa.txt | `test_ma_007_existing_reprocess_codes_unchanged` passed (404 SYNC_LOG_NOT_FOUND, 409 REPROCESS_NOT_SUPPORTED, 200 reprocessed, 409 ALREADY_PROCESSED). `tests/test_ambulance.py` (6 tests incl. `test_reprocess_second_call_409`) passed. Combined run: 16 passed. |
| AC-6 | PASS | pytest-full-suite.txt | `pytest tests -q`: 139 passed, 0 failed. |

Notes: no git repo here, so "test_ambulance unchanged" was not diff-checked; the test passes as written.

REGRESSIONS: none

VERDICT: PASS

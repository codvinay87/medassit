# MA-006 verdict (independent QA)

Backend-only story; no UI. Env: `medassist_test` @5433, `mcp_user`, local Supabase 54322 with run-tests.sh role defaults.

| AC | Result | Evidence | Observed |
|---|---|---|---|
| AC-1 | PASS | pytest-ma006-only.txt | `test_ma_006_missing_provider_message_id_is_422` passed: 422 VALIDATION_ERROR, names provider_message_id, no KeyError/Traceback, no messages row |
| AC-2 | PASS | pytest-ma006-only.txt | 5 parametrized cases ("", "   ", 123, None, ["x"]) all passed |
| AC-3 | PASS | pytest-ma006-only.txt | 4 cases (no channel, no text, text=5, array body) all passed |
| AC-4 | PASS | pytest-ma006-only.txt | "sms" and "" both 422, allowed channels listed, no row |
| AC-5 | PASS | pytest-ma006-only.txt | no token / wrong token return 401 WEBHOOK_REJECTED |
| AC-6 | PASS | pytest-ma006-only.txt | N8N_REPLY_REJECTED WARNING in plain English captured; token not in logs |
| AC-7 | PASS | pytest-ma006-only.txt, api-db-checks.txt | 200 UNMATCHED twice, equal responses; SQL re-run on medassist_test shows count 1 per ma006-* provider_message_id |
| AC-8 | PASS | pytest-full-suite.txt, pytest-qa.txt | Full suite: 129 passed, 0 failed. (First runs with wrong SUPABASE_DB_URL env failed only test_feed, an env issue, not code; rerun with correct roles is clean.) |

MA-006 file alone: 15 passed.

REGRESSIONS: none

VERDICT: PASS

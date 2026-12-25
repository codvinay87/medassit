# Verdict MA-004

Verified: 2026-12-21 ~02:32 IST by qa-playwright  
App: API `http://localhost:8000` (`medassistcopy-api-1`, healthz ok); live DB `medassist` on `medassistcopy-db-1:5433`.  
This story is backend-only. UI Playwright `[MA-004][AC-n]` tests are not required.  
Lock skip: `NO_REPLY_ESCALATION_SKIP_LOCK` was unset in the live API container and in the pytest shell.

**AC-1 SQL:** live job invoked, then `pg_locks` queried on `medassist` → `api-db-checks.txt`  
**AC-2/AC-3/AC-4 pytest:** `pytest.txt`  
**DoD regressions:** `cd web && CI=1 npx playwright test --headed --workers 1 e2e/login-shop.spec.ts e2e/full-journey.spec.ts` → 2 passed (`regression-run.txt`, `regression-run-trace.txt`)

| AC | Result | Evidence | Observed |
|---|---|---|---|
| AC-1 | PASS | `docs/agile/evidence/MA-004/api-db-checks.txt` | Live API health was ok. `NO_REPLY_ESCALATION_SKIP_LOCK` was unset. Container source uses `pg_try_advisory_xact_lock`. QA invoked `_no_reply_escalation()` once on `medassistcopy-api-1` (`JOB_RUN_OK`, exit 0). After that run, `pg_locks` joined with `pg_stat_activity` for advisory key 414242 on live `medassist` returned 0 rows (also 0 rows for `l.objid = 414242`). Recheck after pytest and Playwright still returned 0 rows. |
| AC-2 | PASS | `docs/agile/evidence/MA-004/pytest.txt` | `tests/test_ma_004_no_reply_lock.py` ran with the lock enabled: `test_ma_004_advisory_lock_released_after_run` PASSED and `test_ma_004_no_reply_runs_repeatedly` PASSED (2 passed). The repeated-run test asserts a later run still sets the check-in to `TIMED_OUT` and the ticket to `NEEDS_CALLBACK`. |
| AC-3 | PASS | `docs/agile/evidence/MA-004/pytest.txt` | `tests/test_scheduler_lock.py`: `test_skip_lock_rejected_outside_pytest` PASSED and `test_concurrent_no_reply_escalation_escalates_once` PASSED (2 passed). |
| AC-4 | PASS | `docs/agile/evidence/MA-004/pytest.txt` | First `pytest tests -q` using workspace `.env` as-is: 6 failed, 105 passed, because `.env` pointed `MCP_DATABASE_URL` at live `medassist` and `SUPABASE_DB_URL` at a placeholder host. Re-run of the same suite isolated to `medassist_test` and local Supabase (`scripts/run-tests.sh` DB targets): **111 passed**, 0 failed, 0 skipped. Count is 109 prior tests plus 2 new MA-004 tests. |

REGRESSIONS: none — `e2e/login-shop.spec.ts` and `e2e/full-journey.spec.ts` both passed headed (2 passed). Isolated backend suite 111 passed.

VERDICT: PASS

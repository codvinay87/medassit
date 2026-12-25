# MA-008 verdict (QA re-run, 2026-12-21)

Environment: local Supabase (54322) running; throwaway pgvector Postgres on :5434 as TEST_DATABASE_URL
(the :5433 container belongs to a different checkout, "MedAssist copy", and rejected the medassist password;
the throwaway DB was migrated with alembic + seed, then removed). No app code edited.

| AC | Result | Evidence | Observed |
|---|---|---|---|
| AC-1 | PASS | qa-priv.txt, api-db-checks.txt, qa-pytest-targeted.txt | Live psql: `t | t` for authenticated and serendy_app; pytest test passed. Dev's db reset log shows 120007 applied. |
| AC-2 | PASS | qa-pytest-targeted.txt, qa-120006-hash.txt | test_ma_008_migration_grant_is_guarded passed. Workspace is NOT a git repo, so `git diff` is impossible; instead the 120006 sha256 (0b9ac589…6994e02) matches the dev's recorded hash and mtime is Dec 15 (pre-story). Migration file read: only guarded DO-block grant. |
| AC-3 | PASS | qa-pytest-targeted.txt | ..._runs_without_authenticated_role passed (not skipped) on plain Postgres. |
| AC-4 | PASS | qa-pytest-targeted.txt | ..._grants_when_role_exists_and_is_idempotent passed (not skipped). |
| AC-5 | PASS | qa-supabase-test.txt | `supabase test db`: Files=1, Tests=5, Result: PASS. |
| AC-6 | PASS | qa-pytest-targeted.txt | 10 passed, 0 skipped (4 MA-008 + 6 test_feed). |
| AC-7 | PASS | qa-pytest-full.txt | Full suite incl. supabase/tests/test_import_feed.py: 146 passed, 0 failed, 0 skipped. |

Notes: AC-2 byte-identity is a hash/mtime comparison, not git (no repo) — weaker than the AC wording but consistent with the dev's baseline. I did not re-run `supabase db reset` (AC-1 verified on the live reset DB).

REGRESSIONS: none

VERDICT: PASS

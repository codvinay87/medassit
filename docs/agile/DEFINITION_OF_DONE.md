# Definition of Done (MedAssist)

A story is **Done** only when ALL of the following are true:

1. **Every acceptance criterion passes.** Each AC in `docs/agile/stories/<ID>.md` has its own PASS row, proven by a real run:
   - UI AC: a Playwright test titled `[<ID>][AC-n] ...` passed in a headed run (`cd web && npx playwright test --headed --workers 1 -g "<ID>"`).
   - API/DB AC: the stated pytest, API request or SQL check ran and its output is saved.
2. **Independent verification.** `/qa-playwright` (not the dev, not the Manager) ran the checks and wrote `docs/agile/evidence/<ID>/verdict.md` with one row per AC and a final line `VERDICT: PASS`, with no FAIL rows.
3. **Evidence exists** under `docs/agile/evidence/<ID>/`:
   - `verdict.md`
   - `playwright-report/index.html` (HTML report)
   - `test-results/**/trace.zip`, `video.webm`, screenshots
   - named screenshots such as `ac1-<name>.png` when the AC asks for one
   - `pytest.txt` / `api-db-checks.txt` for API/DB AC
4. **No regressions.** Existing backend pytest, vitest and the existing Playwright specs (`web/e2e/login-shop.spec.ts`, `web/e2e/full-journey.spec.ts`) still pass, unless the story explicitly changes the behaviour they assert.
5. **Tests were not weakened.** No test was deleted, skipped or loosened to get a pass.
6. **Project constraints kept.** Fake demo data only, plain-English logs, no hardcoded or printed secrets, `make secrets-check` clean when relevant.
7. **Board updated.** `docs/agile/SPRINT.md` shows `Done` with links to the evidence.
8. **Nothing committed by agents.** Changes stay uncommitted for Vinay to review and commit.

## Not Done
- "The dev says it works."
- A UI AC with no Playwright test.
- A story In Review with no `verdict.md`.
- Any AC FAIL, or any FAIL row in `verdict.md`.

## Escalation
Each QA FAIL is one round. After **3 failed rounds** the Manager marks the story **Blocked** and asks Vinay.

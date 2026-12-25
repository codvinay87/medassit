---
name: verify-story
description: Verify a MedAssist story against its acceptance criteria by running headed Playwright and backend pytest/API/DB checks, then writing docs/agile/evidence/<ID>/verdict.md. Use when a story is In Review.
---

# Verify a story (acceptance gate)

Input: the story ID (e.g. `MA-002`). Read `docs/agile/stories/<ID>.md` first and list every AC.

## 1. Preconditions
- The app is running: FastAPI on `http://localhost:8000` (`GET /healthz` returns ok) and Next.js on `http://localhost:3000` (or `E2E_BASE_URL`). Seed data loaded (`make seed`).
- `DEMO_SEED_PASSWORD` is exported in the shell that runs Playwright (same value the seed used).
- Every UI AC has a Playwright test titled `[<ID>][AC-n] ...`. A UI AC with no test is **FAIL (missing test)**.

## 2. Run headed Playwright (Vinay watches the browser)
```bash
mkdir -p docs/agile/evidence/<ID>
cd web && PW_HTML_DIR=../docs/agile/evidence/<ID>/playwright-report \
  npx playwright test --headed --workers 1 -g "<ID>" \
  --output ../docs/agile/evidence/<ID>/test-results
```
Record the exit code and the list output (passed/failed per test).

## 3. Run backend checks when the story has API/DB AC
```bash
cd backend && .venv/bin/python -m pytest tests -q -k "<keyword>" 2>&1 | tee ../docs/agile/evidence/<ID>/pytest.txt
```
For SQL checks (e.g. `pg_locks`), run them with `psql` against the local demo DB and save the output to `docs/agile/evidence/<ID>/api-db-checks.txt`. Never print secrets in saved output.

## 4. Check regressions
Run the existing specs too: `cd web && npx playwright test e2e/login-shop.spec.ts e2e/full-journey.spec.ts`. If a story intentionally changes behaviour an old spec asserts (e.g. admin landing page), the story must say so.

## 5. Write the verdict
Create `docs/agile/evidence/<ID>/verdict.md`:

```markdown
# Verdict <ID>
Verified: <date/time IST> by qa-playwright
Command: cd web && npx playwright test --headed --workers 1 -g "<ID>"

| AC | Result | Evidence | Observed |
|---|---|---|---|
| AC-1 | PASS | docs/agile/evidence/<ID>/ac1-<name>.png | <plain English> |
| AC-2 | FAIL | docs/agile/evidence/<ID>/test-results/... | <what was expected vs seen> |

REGRESSIONS: none | <list>
VERDICT: PASS
```

Rules:
- One row per AC. `VERDICT: PASS` only if **every** AC row is PASS and no regression was found; otherwise the last line is `VERDICT: FAIL`.
- Copy the HTML report, traces (`trace.zip`), videos (`video.webm`) and screenshots under `docs/agile/evidence/<ID>/`.
- Never edit application code, specs or expected values to make a check pass.

## 6. Report back
```
STORY: <ID>
AC-1: PASS|FAIL — evidence: <path> — observed: <plain English>
...
REGRESSIONS: <list or none>
VERDICT: PASS|FAIL
ARTIFACTS: <html report>, <trace paths>, <video paths>, <screenshot paths>
```

Viewing evidence later: `cd web && npx playwright show-report ../docs/agile/evidence/<ID>/playwright-report` and `npx playwright show-trace <trace.zip>`.

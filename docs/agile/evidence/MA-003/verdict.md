# Verdict MA-003

Verified: 2026-12-21 ~02:15 IST by qa-playwright (re-verification round 2)  
App: API `http://localhost:8000` (`medassistcopy-api-1`, healthz ok); web via Playwright `pnpm dev` (`CI=1`).  
**Story command:** `cd web && CI=1 npx playwright test --headed --workers 1 -g "MA-003" --output ../docs/agile/evidence/MA-003/test-results --trace on --reporter=html,list` → `ma003-run-r2.txt` (5 passed, ~2.8m)  
**Regression:** `cd web && CI=1 npx playwright test --headed --workers 1 e2e/login-shop.spec.ts e2e/full-journey.spec.ts` → `regression-run-r2.txt` (2 passed)

| AC | Result | Evidence | Observed |
|---|---|---|---|
| AC-1 | PASS | `ac1-rag-results.png`, `test-results/stories-MA-003-call-screen-4c32b-dance-streams-cited-results/trace.zip` | Moderate symptom search streamed SSE; cited `rag-result` with `rag-source-title` visible. |
| AC-2 | PASS | `test-results/stories-MA-003-call-screen-6cea1--reachable-sent-on-complete/trace.zip` | Three outcome options shown; completing with “Not reachable” sent `outcome: "not_reachable"`. |
| AC-3 | PASS | `test-results/stories-MA-003-call-screen-304ac-s-text-after-symptom-logged/trace.zip` | After symptom logged, Summary called `POST .../summary`; summary text appeared (~2.1m in serial suite). |
| AC-4 | PASS | `test-results/stories-MA-003-call-screen-6c9f4--does-not-complete-the-call/trace.zip` | Meta/Control+C did not POST `/complete` and no “Call completed” message. |
| AC-5 | PASS | `test-results/stories-MA-003-call-screen-02e1b-mer-cannot-view-call-screen/trace.zip` | Customer on `/shop`; call workspace not shown (route guard). |

REGRESSIONS: none — `login-shop` and `full-journey` passed (`regression-run-r2.txt`).

VERDICT: PASS
# MA-009 verdict (QA round 2)

| AC | Result | Evidence | Observed |
|---|---|---|---|
| AC-1 | PASS | vitest.txt | `[MA-009][AC-1]` passed: `@import` is the first statement, before every `@tailwind`. |
| AC-2 | PASS | ac2-login.png, playwright-report/, playwright-run.txt | Headed run passed: Google Fonts css2 (Inter + JetBrains Mono) and gstatic woff2 returned 200 on /login. |
| AC-3 | PASS | playwright-report/, playwright-run.txt | Body font starts with Inter and an Inter face is `loaded`. |
| AC-4 | PASS | ac4-mono.png, playwright-run.txt | /shop SKU `.font-mono` uses JetBrains Mono and the face is `loaded`. |
| AC-5 | PASS | regression-run.txt, regression-report/ | MA-001 and MA-002: 10 of 10 passed, including `[MA-001][AC-6]` (reprocess now accepts 200, 409 or 422). |

REGRESSIONS: none

VERDICT: PASS

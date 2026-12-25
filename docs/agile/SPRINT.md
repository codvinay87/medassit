# Sprint 1 — MedAssist demo blockers

Goal: fix the critical and high QA findings so every role can complete the demo flow, with Playwright/pytest proof for each story.

Statuses: `Ready` -> `In Progress` -> `In Review` -> `Done`, or `Blocked`. Only the Agile Manager changes status. `Done` needs `docs/agile/evidence/<ID>/verdict.md` with `VERDICT: PASS`.

| ID | Story | Priority | Owner (dev) | Status | QA rounds | Evidence |
|---|---|---|---|---|---|---|
| [MA-001](stories/MA-001.md) | Admin login lands on `/admin` + live admin actions | P0 | frontend-dev | Done | 1 | [verdict](evidence/MA-001/verdict.md) · [report](evidence/MA-001/playwright-report/index.html) · [ac1](evidence/MA-001/ac1-admin-landing.png) · [ac4](evidence/MA-001/ac4-sync-logs.png) · [ac6](evidence/MA-001/ac6-admin-tabs.png) |
| [MA-002](stories/MA-002.md) | Customer `/shop`: 30 medicines, 8 life-saving badges, wallet order | P0 | frontend-dev | Done | 1 | [verdict](evidence/MA-002/verdict.md) · [report](evidence/MA-002/playwright-report/index.html) · [ac1](evidence/MA-002/ac1-shop.png) · [ac2](evidence/MA-002/ac2-orders.png) |
| [MA-003](stories/MA-003.md) | Medical Support call screen: RAG guidance, outcome, summary, no Cmd/Ctrl+C hijack | P0 | frontend-dev | Done | 1 | [verdict](evidence/MA-003/verdict.md) · [report](evidence/MA-003/playwright-report/index.html) · [ac1](evidence/MA-003/ac1-rag-results.png) |
| [MA-004](stories/MA-004.md) | Scheduler no-reply advisory lock leak fix | P0 | backend-dev | Done | 0 | [verdict](evidence/MA-004/verdict.md) · [pytest](evidence/MA-004/pytest.txt) · [sql](evidence/MA-004/api-db-checks.txt) · [report](evidence/MA-004/playwright-report/index.html) |

## Notes
- Run dev subagents one at a time.
- QA rounds = number of `VERDICT: FAIL` results for the story. At 3, set `Blocked` and ask Vinay.

# Sprint 2 — MedAssist backlog close-out

Goal: MA-005 through MA-011

Statuses: `Ready` -> `In Progress` -> `In Review` -> `Done`, or `Blocked`. Only the Agile Manager changes status. `Done` needs `docs/agile/evidence/<ID>/verdict.md` with `VERDICT: PASS`.

| ID | Story | Priority | Owner (dev) | Status | QA rounds | Evidence |
|---|---|---|---|---|---|---|
| [MA-005](stories/MA-005.md) | Ticket detail `/tickets/[id]`: timeline, messages, symptoms, cost, AI summary, resend check-in, callback done, close | P1 | frontend-dev | In Review | 1 | verdict.md out of sync (FAIL) — re-QA |
| [MA-006](stories/MA-006.md) | n8n reply webhook returns 422, not 500, for a missing or invalid `provider_message_id` | P1 | backend-dev | Done | 0 | [verdict](evidence/MA-006/verdict.md) · [pytest](evidence/MA-006/pytest-full-suite.txt) |
| [MA-007](stories/MA-007.md) | Admin sync-log reprocess returns 422, not 500, when the stored webhook payload is malformed | P1 | backend-dev | Done | 0 | [verdict](evidence/MA-007/verdict.md) · [pytest](evidence/MA-007/pytest-full-suite.txt) |
| [MA-008](stories/MA-008.md) | Portable `GRANT SELECT ON public.area_feed TO authenticated` | P2 | backend-dev | Done | 0 | [verdict](evidence/MA-008/verdict.md) · [pytest](evidence/MA-008/qa-pytest-full.txt) |
| [MA-009](stories/MA-009.md) | Inter and JetBrains Mono fonts load (move the CSS `@import` before `@tailwind`) | P2 | frontend-dev | Done | 1 | [verdict](evidence/MA-009/verdict.md) · [ac2](evidence/MA-009/ac2-login.png) · [ac4](evidence/MA-009/ac4-mono.png) |
| [MA-010](stories/MA-010.md) | `/feed` tabs and Save buttons meet the 48 px touch target | P2 | frontend-dev | Done | 0 | [verdict](evidence/MA-010/verdict.md) · [report](evidence/MA-010/playwright-report/index.html) · [ac1](evidence/MA-010/ac1-tabs.png) |
| [MA-011](stories/MA-011.md) | Design gaps: ambulance booking sheet and the Driver, Rider and Store Operator pages | P2 | frontend-dev | Done | 0 | [verdict](evidence/MA-011/verdict.md) · [report](evidence/MA-011/playwright-report/index.html) · [ac1](evidence/MA-011/ac1-booking-sheet.png) · [pytest](evidence/MA-011/pytest.txt) |

---
name: write-story
description: Write or refine an unambiguous MedAssist user story with Given/When/Then acceptance criteria, each naming the role, route or endpoint, observable outcome and [MA-xxx][AC-n] proof. Use when adding backlog items or fixing vague acceptance criteria.
---

# Write a testable MedAssist story

Use this when creating a new story in `docs/agile/stories/MA-xxx.md` or refining one whose acceptance criteria are vague.

## Steps
1. Find the next free ID (`MA-005`, ...). Check `docs/agile/BACKLOG.md`.
2. Read the source: the QA finding, the relevant page under `web/src/app/`, the API router under `backend/app/api/v1/`, and the mockup under `docs/ui/UI Designs/<screen>/code.html` if one exists.
3. Write the story with the template below.
4. Self-check every AC against the rules. Reject and rewrite any AC that fails a rule.
5. Add the story to `docs/agile/BACKLOG.md` (and to `docs/agile/SPRINT.md` with status `Ready` if it is in the current sprint).

## Template

```markdown
# MA-xxx — <short title>
- Status: Ready
- Sprint: <n>
- Priority: P0 | P1 | P2
- Role(s): <seeded role and account>
- Source finding: <BUG-xx and file:line>
- Design reference: docs/ui/UI Designs/<screen>/code.html (if any)
- Depends on: <IDs or none>

## User story
As a <role>, I want <capability>, so that <benefit>.

## Scope
- In: ...
- Out: ...

## Acceptance Criteria
- **AC-1 (<UI|API|DB|Regression>):**
  - Given <role + seeded account + starting state>
  - When <action on exact route or endpoint>
  - Then <observable result: URL, visible text, count, status code, DB row/state>
  - **Proof:** Playwright `[MA-xxx][AC-1]` in `web/e2e/stories/MA-xxx-<slug>.spec.ts` + screenshot `docs/agile/evidence/MA-xxx/ac1-<name>.png` (or pytest/API/SQL check recorded in `api-db-checks.txt`).

## Required verification command
`cd web && npx playwright test --headed --workers 1 -g "MA-xxx"`

## Evidence required for Done
- `docs/agile/evidence/MA-xxx/verdict.md` with every AC = PASS and `VERDICT: PASS`
- HTML report, trace, video, screenshots
```

## AC rules (all required)
- Every AC uses **Given/When/Then** and names four things: the **role and seeded account**, the **exact route or API endpoint**, the **observable outcome**, and the **exact proof** (`[MA-xxx][AC-n]` test title or a named API/DB check).
- No subjective words ("nice", "fast", "works", "looks right") unless tied to a number or a visible element.
- Each AC is independently testable and small enough to pass or fail on its own.
- Role-based features include at least one **negative or permission** case (e.g. a non-admin gets 403 or is redirected).
- Include a **regression** AC for neighbouring roles when routing or permissions change.
- Include a **design** AC when a mockup exists, naming the mockup file.
- Backend-only behaviour (jobs, locks, webhooks) gets API/DB/pytest proof instead of Playwright.

## Seeded accounts and key routes
- Accounts: `admin@demo`, `support@demo` (medical_support), `rider1@demo`, `driver1@demo` (ambulance_driver), `store1@demo`, `customer1@no-email.invalid`. Password: `DEMO_SEED_PASSWORD` env var.
- Pages: `/login`, `/shop`, `/orders`, `/feed`, `/alerts`, `/tickets`, `/tickets/[id]`, `/calls/[orderId]`, `/checkin/[code]`, `/rider`, `/driver`, `/store`, `/admin`.
- APIs: `POST /api/v1/auth/login`, `GET /api/v1/catalog`, `POST /api/v1/orders`, `GET /api/v1/me/wallet`, `GET /api/v1/me/orders`, `POST /api/v1/calls/{call_id}/start`, `POST /api/v1/calls/{call_id}/complete`, `POST /api/v1/tickets/{ticket_id}/symptoms/stream`, `POST /api/v1/tickets/{ticket_id}/summary`, `GET /api/v1/admin/users`, `GET /api/v1/admin/sync-logs`.

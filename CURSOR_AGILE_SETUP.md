# MedAssist — Cursor Agile Multi-Agent + Playwright kit

This kit turns the main Cursor chat into an **Agile Manager** that delegates to specialist subagents and only marks a story **Done** when independent Playwright/pytest evidence says every acceptance criterion passed. You can watch each check run in a visible browser.

## What is inside

```
.cursor/
  mcp.json                         Playwright MCP (headed browser by default, isolated profile)
  hooks.json                       beforeShellExecution -> block git writes; stop -> Definition-of-Done gate
  hooks/block-git-write.sh         denies git commit/push/merge/rebase/reset --hard/tag/checkout -b
  hooks/dod-gate.sh                re-prompts the Manager if a story is In Review/Done without VERDICT: PASS
  rules/agile-process.mdc          Manager role, state machine, sequential devs, 3-round cap
  rules/project-constraints.mdc    no git writes, fake data, plain-English logs, no secrets, no weakened tests
  rules/playwright-evidence.mdc    [MA-xxx][AC-n] naming, role fixtures, evidence paths
  skills/write-story/SKILL.md      story + AC template and rules
  skills/verify-story/SKILL.md     how to run the headed gate and write verdict.md
  skills/sprint-review/SKILL.md    sprint summary with evidence links
  agents/product-owner.md          drafts testable stories (readonly)
  agents/backend-dev.md            FastAPI / Alembic / jobs / n8n
  agents/frontend-dev.md           Next.js + Playwright specs
  agents/qa-playwright.md          independent verifier (writes evidence only)
docs/agile/
  DEFINITION_OF_DONE.md  BACKLOG.md  SPRINT.md (Sprint 1: MA-001..MA-004, Ready)
  stories/MA-001.md .. MA-004.md
  evidence/.gitkeep
web/
  playwright.config.ts             trace/video/screenshot on, workers 1, slowMo 250
  e2e/fixtures/auth.ts             loginAs(page, role) for the 6 seeded roles
  e2e/stories/MA-002-shop-catalog.spec.ts   reference spec for [MA-002][AC-1] and [MA-002][AC-2]
```

## Setup (on your Mac)

1. **Unzip into the MedAssist repo root** (the folder that contains `backend/`, `web/`, `scripts/`):
   ```bash
   cd /path/to/MedAssist
   unzip -o `/Downloads/medassist-cursor-agile-kit.zip
   chmod +x .cursor/hooks/*.sh
   ```
   This **replaces** `web/playwright.config.ts`. The new one keeps the old `globalSetup` (demo wallet reset) and `webServer` (`pnpm dev`). If you already have `.cursor/mcp.json`, back it up first and merge the `playwright` entry.

2. **Install Playwright** (the repo already lists `@playwright/test`; this makes sure it and Chromium are present):
   ```bash
   cd web && pnpm add -D @playwright/test && npx playwright install chromium
   cd ..
   ```

3. **Make the demo password available to Playwright.** The login fixture reads `DEMO_SEED_PASSWORD` from the environment or from the repo-root `.env`. It is never hardcoded. If your `.env` leaves it empty, the seed used its built-in demo default, so export the same value in the terminal/Cursor session that runs tests.

4. **Start the app** as usual (Postgres + `make seed`, FastAPI on port 8000, Next.js on port 3000).

5. **Reload Cursor** (Cmd+Shift+P -> "Developer: Reload Window") so it picks up rules, agents, skills, hooks and MCP.

6. **Verify MCP and hooks:**
   - Cursor Settings -> MCP: `playwright` is listed and enabled. Ask the chat to open `http://localhost:3000/login`; a visible browser window should open.
   - Cursor Settings -> Hooks: `block-git-write.sh` and `dod-gate.sh` are listed. Ask the chat to run `git status` (allowed). Do not ask it to commit.
   - Hooks log: open the Hooks output channel if a hook does not fire.
   - Note: this repo's `.gitignore` lists `.cursor/mcp.json`, so that file stays local and is not committed.

7. **Check the reference spec** (it should FAIL until MA-002 is built, because `/shop` currently shows only insulin; that failure is the starting point):
   ```bash
   cd web && npx playwright test --headed --workers 1 -g "MA-002"
   ```

## First Sprint 1 kickoff prompt (paste into the main Cursor chat)

```
You are the Agile Manager for MedAssist. Follow .cursor/rules/agile-process.mdc and docs/agile/DEFINITION_OF_DONE.md.

Start Sprint 1 from docs/agile/SPRINT.md:
1. Read docs/agile/stories/MA-001.md. Check that every acceptance criterion is testable (role, route/endpoint, observable result, [MA-001][AC-n] proof). If not, ask /product-owner to refine it.
2. Set MA-001 to In Progress and delegate to /frontend-dev only (one dev at a time). Include the story ID, all ACs, file scope web/src/** and web/e2e/**, and the note about web/e2e/full-journey.spec.ts.
3. When the dev reports back, set MA-001 to In Review and delegate to /qa-playwright to run: cd web && npx playwright test --headed --workers 1 -g "MA-001".
4. Mark MA-001 Done only if verdict.md shows every AC PASS and VERDICT: PASS with evidence files present. On FAIL, send the failing AC back to the dev; after 3 failed rounds set Blocked and ask me.
5. Update docs/agile/SPRINT.md after every status change. Do not commit or push.
Show me a short plain-English status after each step.
```

Then continue with MA-002, MA-003 and MA-004 the same way. At the end, run `/sprint-review`.

## Watching and replaying

- Live: headed Playwright runs (`--headed`) and the Playwright MCP browser.
- Replay: `cd web && npx playwright show-report ../docs/agile/evidence/MA-002/playwright-report`, `npx playwright show-trace <trace.zip>`, and the `video.webm` files under `docs/agile/evidence/<ID>/test-results/`.
- Interactive debugging: `cd web && npx playwright test --ui`.

## Notes
- `qa-playwright` is intentionally **not** `readonly`, because readonly mode can block writing `test-results/` and `verdict.md`. Its prompt forbids editing `backend/`, `web/src/` and `web/e2e/`.
- The stop gate stops re-prompting after 3 automatic follow-ups (`loop_limit: 3`) so it cannot loop forever.

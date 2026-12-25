---
name: sprint-review
description: Summarise the current MedAssist sprint for Vinay - Done, Blocked and open stories - with clickable paths to each story's verdict, HTML report, traces, videos and screenshots. Use at the end of a sprint or when Vinay asks for a status review.
---

# Sprint review

1. Read `docs/agile/SPRINT.md` and each `docs/agile/stories/MA-xxx.md`.
2. For every story, read `docs/agile/evidence/MA-xxx/verdict.md` if it exists, and list the evidence files:
   ```bash
   ls -R docs/agile/evidence/
   ```
3. Check consistency: a story marked Done must have `VERDICT: PASS` and no FAIL rows. If not, say so plainly and do not call it Done.
4. Write the review in plain English:

```markdown
# Sprint <n> review — <date IST>

## Summary
- Done: <n> | Blocked: <n> | In Review: <n> | Open: <n>

## Done
### MA-xxx — <title>
- Verdict: [verdict.md](docs/agile/evidence/MA-xxx/verdict.md) — VERDICT: PASS
- HTML report: [playwright-report/index.html](docs/agile/evidence/MA-xxx/playwright-report/index.html)
- Trace: [trace.zip](docs/agile/evidence/MA-xxx/test-results/<folder>/trace.zip)
- Video: [video.webm](docs/agile/evidence/MA-xxx/test-results/<folder>/video.webm)
- Screenshots: [ac1-<name>.png](docs/agile/evidence/MA-xxx/ac1-<name>.png)
- What changed (plain English): ...

## Blocked
### MA-xxx — <title>
- Failed AC: ...; rounds: 3; decision needed from Vinay: ...

## Still open
- MA-xxx — <status>

## Suggested next sprint
- ...
```

5. Use the real file paths from `ls -R` (Playwright names result folders after the test title). Add replay commands: `cd web && npx playwright show-report ../docs/agile/evidence/MA-xxx/playwright-report`.
6. Do not commit. Remind Vinay that the changes are uncommitted for him to review.

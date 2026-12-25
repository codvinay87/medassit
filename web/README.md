# MedAssist web (M7)

Next.js customer + staff UI. Wire to `NEXT_PUBLIC_API_BASE_URL`. Access and refresh tokens live in the in-memory module `src/lib/session.ts` only (never `localStorage` or cookies; R-135).

## Commands

```bash
pnpm install
pnpm dev
pnpm test
```

Playwright journey: **see docs/MANUAL-STEPS.md step 7** (not automated in CI yet).
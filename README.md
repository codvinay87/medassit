# MedAssist

Blinkit-style **medical support demo**: customer web shop, life-saving order alerts, cited call scripts (RAG), tri-channel check-ins (n8n), ambulance flow, MCP tools, and Serendy area feed in Supabase.

**Demo only. In an emergency call 112.** Not medical advice.

## What I built

- **FastAPI backend** — wallet orders, tickets, webhooks (HMAC + idempotency), SSE alerts, RAG symptom search, outbox to n8n, MCP-facing automation.
- **Next.js dashboard** — six roles, in-memory Bearer auth, MedQuick Clinical UI.
- **n8n workflows** — WF1 check-in, WF2 replies, WF3 Sheets, WF-ERR (exports under `n8n/workflows/`, credentials stripped).
- **MCP server** — four tools for Claude Desktop (local config gitignored).
- **Supabase module** — partner feed, RLS, idempotent importer (`supabase/`).
- **Tests** — pytest (unit + integration + webhook replay), pgTAP, Vitest, Playwright journey.

AI-assisted pieces (migrations layout, boilerplate) were reviewed and edited; demo data is fake end-to-end.

## Architecture

See `docs/ui/` and the sequence diagram in [`PLAN.md`](PLAN.md). Runtime: Docker Compose (Postgres/pgvector, API, n8n, Ollama, web).

## Quick start

From a clean clone (Docker Desktop running). Copy only [`.env.example`](.env.example) — do not commit `.env`.

```bash
git clone <your-repo-url> MedAssist && cd MedAssist
cp .env.example .env
```

In `.env`, set non-placeholder secrets (generate random strings):

- `JWT_SECRET`, `POSTGRES_PASSWORD`, `N8N_ENCRYPTION_KEY`, `DB_POSTGRESDB_PASSWORD`
- `ORDER_WEBHOOK_SECRET`, `INTERNAL_TOKEN`, `N8N_INBOUND_TOKEN`
- Match `DATABASE_URL` / `TEST_DATABASE_URL` Postgres user password with `POSTGRES_PASSWORD`

For **laptop demo without Gemini**, set `EMBEDDING_PROVIDER=ollama`, `CHAT_PROVIDER=ollama` (Compose already defaults API to Ollama). For **pytest-only** on the host, `EMBEDDING_PROVIDER=fake` and `CHAT_PROVIDER=fake` are set by `tests/conftest.py`; the API container still needs `ollama` or a `GEMINI_API_KEY` if providers stay `gemini`.

**Local Supabase feed tests** (optional until `make test`): point `SUPABASE_DB_URL` and `SUPABASE_IMPORT_DB_URL` at `127.0.0.1:54322` as in `.env.example` comments; run `supabase start` from repo root.

```bash
./scripts/startup.sh
```

**Expect:** `Seed complete (idempotent).`, `curl -s http://localhost:8000/healthz` → `{"status":"ok","db":"ok"}`.

Web: [http://localhost:3000](http://localhost:3000) (after `cd web && pnpm install && pnpm dev`, or use Compose if configured) · API: [http://localhost:8000/healthz](http://localhost:8000/healthz)

Demo logins use `DEMO_SEED_PASSWORD` from `.env` (default `demo-password`), e.g. `customer1@no-email.invalid`, `support@demo`.

## Environment variables

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | Main Postgres (medassist) |
| `TEST_DATABASE_URL` | Isolated DB for pytest (`medassist_test` on :5433) |
| `JWT_SECRET` | Signs access/refresh JWTs |
| `ORDER_WEBHOOK_SECRET` | HMAC for `POST /webhooks/orders` |
| `INTERNAL_TOKEN` | `X-Internal-Token` for n8n → API |
| `N8N_BASE_URL` / `N8N_INBOUND_TOKEN` | Outbox → n8n |
| `WHATSAPP_ENABLED` | When false, WF1 skips WhatsApp |
| `CHECKIN_WAIT_MINUTES` | WF1 wait (use `1` for demos) |
| `NO_REPLY_TIMEOUT_MINUTES` | Scheduler escalation (default 60) |
| `AMBULANCE_ARRIVAL_SIM_SECONDS` | Simulated driver arrival |
| `CORS_ORIGINS` | Web origin (default `http://localhost:3000`) |
| `EMBEDDING_PROVIDER` / `CHAT_PROVIDER` | `fake`, `ollama`, or `gemini` |
| `GEMINI_API_KEY` | Required when using Gemini providers |
| `SUPABASE_DB_URL` | Feed API (`serendy_app`) |
| `SUPABASE_IMPORT_DB_URL` | Feed importer (`serendy_importer`) |
| `MCP_USER_PASSWORD` | DB role for MCP tools |
| `DEMO_SEED_PASSWORD` | Password for seeded demo users |
| `NEXT_PUBLIC_API_BASE_URL` | Web → API base |

Full list and placeholders: [`.env.example`](.env.example).

## Demo videos

| § | Title | Summary | Proves (freelance kit) | Link |
|---|--------|---------|-------------------------|------|
| 9.4.1 | Autostep — I built this | Shop order → live alert → MCP tools → cited call script → test gate | **Autostep MCP + RAG** | TODO-K3 |
| 9.4.2 | DPDA — n8n check-in loop | Call complete → WF1 tri-channel send → reply `3` escalation → credential failure → strip-safe exports | **DPDA n8n** | TODO-K3 |
| 9.4.3 | Serendy — feed + RLS | pgTAP, area-scoped `/feed`, idempotent import, optional `REVIEW.md` | **Serendy Supabase review** | TODO-K3 |

Scripts (no recording in CI): [`docs/DEMO-SCRIPTS.md`](docs/DEMO-SCRIPTS.md). After recording, replace each `TODO-K3` with a public Loom/YouTube URL.

## Tests

```bash
make test          # pytest + supabase pgTAP + Vitest + Playwright journey
make secrets-check # gitleaks detect (install gitleaks locally)
```

CI runs backend pytest, Supabase import pytest, Vitest, and gitleaks; **pgTAP** and **Playwright** run locally via `make test`.

Requires: Docker Postgres on **5433** (`medassist_test` for pytest, separate from API `medassist`), API on **8000**, Supabase local on **54322**, web deps (`cd web && pnpm install`). `make test` resets local Supabase and prepares `medassist_test` each run.

## Security and privacy

- Secrets only in `.env` (gitignored). Run `make secrets-check` before making the repo public.
- CORS allows `http://localhost:3000` by default.
- Logs use plain English codes; no passwords, tokens, or full message bodies.
- Fake demo identities (`@no-email.invalid`, `+9198000001xx`). Optional real phone only via `DEMO_CUSTOMER_PHONE` in `.env`.
- **ASSUMPTION:** 30-day retention for messages and symptom logs (documented only; no nightly job in repo).

## Scope (not included)

- Production hosting, real payments, GPS, or clinical validation.
- Stage/prod environments; laptop Docker + optional Supabase cloud only.

## Manual setup

See [`docs/MANUAL-STEPS.md`](docs/MANUAL-STEPS.md) for keys, n8n, MCP, Supabase cloud, demo recordings, and go-public checklist.
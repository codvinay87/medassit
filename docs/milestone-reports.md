# Milestone reports

## A — M6b fixes

**Built:** R-039 wallet integration tests (402 unchanged, idempotency, parallel debit); RBAC tests (R-050, R-070, R-064); migrations `0006_task_costs_ref_unique`, `0007_doc_chunks_embedding_model`; `task_costs` `ON CONFLICT` insert; ticket summary R-047 JSON (no 503).

**Checks (local):**

```
pytest tests/integration/test_wallet_orders.py -q  → 3 passed
pytest tests/integration/test_rbac_shop_admin.py -q → 6 passed, 1 skipped
```

**Open:** none.

---

## B — AI provider switch (O9)

**Built:** `backend/app/shared/ai/` (gemini/ollama/fake), `CHAT_PROVIDER` / `EMBEDDING_PROVIDER`, startup validation, `embedding_model` column + search filter + `make reindex`, provider-scoped `cost_rates`, `AI_EMBEDDING_DONE` / `AI_CHAT_DONE` logs, `tests/test_ai_provider.py`.

**Checks:**

```
pytest tests/test_ai_provider.py -q → 3 passed
pytest tests/test_rag.py -q → (with fake provider + embedding_model sync)
```

**Deviations:** Gemini via REST (httpx), not official SDK. `EMBEDDINGS_PROVIDER` kept as legacy alias.

**Open:** Run **manual step 1–2** before Gemini-backed demos.

---

## C — M7 Web UI

**Built:** Next.js 15 app (`web/`) wired to existing API: in-memory Bearer auth + refresh (R-005, R-135–R-137), client route guards (R-006), `apiFetch` + fetch SSE helper (R-136), TanStack Query refresh with `RefreshButton` IST label (R-007, R-138), MedQuick Clinical Tailwind pages for login, shop, orders, check-in (3 buttons, R-045–R-046, R-132), alerts/calls/tickets, admin, rider, store, driver (R-030–R-033, R-131, R-133, R-139, R-142, R-143). Order detail includes `call_id` for call screen wiring.

**Checks (local):**

```
cd web && pnpm test
```

```
 RUN  v2.1.9 …/web
 ✓ src/lib/session.test.ts (1 test)
 ✓ src/components/RefreshButton.test.tsx (2 tests)
 Test Files  2 passed (2)
      Tests  3 passed (3)
```

```
cd web && pnpm exec playwright test
```

```
Running 1 test using 1 worker
  ✓  e2e/login-shop.spec.ts:3:1 › customer login and place insulin order (2.7s)
  1 passed (8.4s)
```

**M7 carry-over fixes:** R-050 now `pytest.skip`s when no DS-CP-01 order (no “run seed first” failure); compose passes `CHAT_PROVIDER` / `EMBEDDING_PROVIDER` from `.env` (default `ollama`); refresh token documented in `web/README.md` + `session.ts`; alerts page uses `openBearerStream` with reconnect backoff (R-010, R-136).

**M7 requirement coverage:**

| Req | Page / artifact |
|-----|------------------|
| R-005 | `web/src/app/login/page.tsx` |
| R-006 | `web/src/lib/routes.ts` |
| R-007 | `web/src/components/RefreshButton.tsx` |
| R-008 | `web/src/app/orders/page.tsx` |
| R-009 | `web/src/app/orders/page.tsx` (detail via list → check-in link) |
| R-010 | `web/src/app/alerts/page.tsx` + `web/src/lib/api/sse.ts` |
| R-011 | `web/src/app/tickets/[id]/page.tsx` |
| R-030 | `web/src/app/alerts/page.tsx` |
| R-031 | `web/src/app/calls/[orderId]/page.tsx` |
| R-032 | `web/src/app/tickets/page.tsx` |
| R-033 | `web/src/app/tickets/[id]/page.tsx` |
| R-045 | `web/src/app/checkin/[code]/page.tsx` |
| R-046 | `web/src/app/checkin/[code]/page.tsx` |
| R-131 | `web/src/app/rider/page.tsx` |
| R-132 | `web/src/app/checkin/[code]/page.tsx` |
| R-133 | `web/src/app/store/page.tsx` |
| R-135 | `web/src/lib/session.ts` (memory only) |
| R-136 | `web/src/lib/api/sse.ts` |
| R-137 | `web/src/lib/session.ts` |
| R-138 | `web/src/components/RefreshButton.tsx` |
| R-139 | `web/src/app/admin/page.tsx` |
| R-142 | `web/src/app/shop/page.tsx` (disclaimer via layout) |
| R-143 | `web/src/app/driver/page.tsx` |

**Small fixes (earlier pass):** second `delivered` → **409**; AI `fake` gated to pytest; seed `BLK-SEED-CP-01`.

**Deviations:** Playwright `global-setup` tops up demo customer wallet via `docker exec` when DB container is present.

**Open issues:** Set `GEMINI_API_KEY` in `.env` for Gemini-backed API outside Docker.

---

## C — M8 Supabase Serendy feed

**Built:** Six migrations (`20260215120001`–`000006`: tables, **roles before RLS**, policies, indexes, `area_feed` view); `supabase/seed.sql`; pgTAP `supabase/tests/rls.test.sql`; `supabase/import/import_feed.py` + `sample_feed.json`; backend `app/supabase_db.py`, `app/services/feed.py`, `GET/POST/DELETE /api/v1/feed`; customer `web/src/app/feed/page.tsx`. **O10** WhatsApp off-switch verified (`tests/test_whatsapp_disabled.py`). **Not written here (manual):** `supabase/ai-generated/schema_from_ai.sql`, `supabase/REVIEW.md` — see `docs/MANUAL-STEPS.md` optional Serendy section.

**Checks (local, pasted):**

```
supabase db reset
```

```
Target: local stack (127.0.0.1:54322)
…
Finished supabase db reset.
```

```
supabase test db
```

```
/Users/vinaysinghania/Downloads/MedAssist/supabase/tests/rls.test.sql .. ok
All tests successful.
Files=1, Tests=5 …
Result: PASS
```

```
pytest supabase/tests/test_import_feed.py -q
```

```
3 passed in 0.40s
```

```
pytest tests/ -k feed -q   # from backend/
```

```
5 passed, 94 deselected in 1.68s
```

**Flow 8 importer logs (after reset; first run on DB that still has one seed catalog row may show 39 inserted / 1 skipped):**

```
FEED_IMPORT_STARTED | Feed import started from sample_feed.json as serendy_importer
FEED_ROW_REJECTED | Row 14 rejected: reason="price is negative"
FEED_ROW_REJECTED | Row 41 rejected: reason='image_url is invalid'
FEED_IMPORT_DONE | Feed import finished: 39 inserted, 0 updated, 2 rejected, 1 skipped
FEED_IMPORT_STARTED | Feed import started from sample_feed.json as serendy_importer
FEED_IMPORT_DONE | Second run: 0 inserted, 0 updated, 42 skipped (nothing changed)
```

**Open:** Cloud `supabase link` + passwords in `.env` for non-local demos; **R-109** REVIEW.md after you generate `schema_from_ai.sql`.

### M8 pre-M9 fixes (2025-12-16)

**R-050:** missing DS-CP-01 order → `pytest.fail("seed missing: run make seed")` (not skip). Example failure output:

```
E       Failed: seed missing: run make seed
```

With seed present: `test_r050_store_operator_forbidden_other_store_order` → **1 passed**.

**Role passwords:** removed literals from `supabase/migrations/20260215120003_roles_serendy_app_serendy_importer.sql` (roles `NOLOGIN` only). Local login passwords: `supabase/scripts/set_local_role_passwords.sh` (`SERENDY_APP_PASSWORD` / `SERENDY_IMPORTER_PASSWORD`). Cloud `ALTER ROLE` steps: `docs/MANUAL-STEPS.md` § **M8 — Supabase cloud role passwords** (starts ~line 85).

**RLS claims:** `backend/app/supabase_db.py` uses `set_config(..., true)` inside `conn.begin()` per request. **Test:** `tests/test_feed.py::test_feed_rls_claims_do_not_leak_on_pooled_connection` (pool size 1, users A then B).

**Importer second run:** invalid rows re-rejected every run; log `0 inserted, 0 updated, 40 skipped, 2 rejected`. **Test:** `supabase/tests/test_import_feed.py::test_second_run_skips_all`.

**WhatsApp WF1:** Scrub sets top-level `whatsapp_enabled` from `Boolean(p?.channels?.whatsapp_enabled)` (missing → false). Wait node output is that item’s `json` (same fields). IF **WhatsApp Enabled** reads `$('Wait 30 Min').item.json.whatsapp_enabled` === true. Outbox sets `channels.whatsapp_enabled` via `attach_delivery_channels` in `backend/app/services/checkin_channels.py`. **Test:** `tests/test_whatsapp_disabled.py` runs `_no_reply_escalation()` and asserts no `NO_REPLY_TIMEOUT`, no `WF-ERR`, ticket stays `CHECKIN_SENT`.

**M8 requirement coverage:**

| Req | Evidence |
|-----|----------|
| R-034 | Migrations + RLS + idempotent import + area feed view |
| R-042 | `backend/app/api/v1/feed.py` — `tests/test_feed.py` |
| R-043 | POST save — `test_feed_save_unsave` |
| R-044 | DELETE unsave — `test_feed_save_unsave` |
| R-105 | `supabase/migrations/20260215120003` … `000006` + `supabase/scripts/set_local_role_passwords.sh` |
| R-106 | `supabase/tests/rls.test.sql` — `supabase test db` |
| R-107 | `supabase/import/import_feed.py` — `supabase/tests/test_import_feed.py` |
| R-108 | `app/supabase_db.py` + `test_feed_rls_claims_do_not_leak_on_pooled_connection` |
| R-109 | **Manual** — `schema_from_ai.sql` + `REVIEW.md` (`docs/MANUAL-STEPS.md`) |
| R-150 | `tests/test_feed.py::test_settings_excludes_import_db_url`, `tests/test_mcp.py` |

**Checks (rerun after `supabase db reset` + `bash supabase/scripts/set_local_role_passwords.sh`):**

```
supabase test db → Result: PASS (5 tests)
pytest supabase/tests/test_import_feed.py -q → 3 passed
pytest tests/ -k feed -q → 6 passed
pytest tests/ -q → 100 passed, 1 warning
```

**Flow 8 (second run excerpt):**

```
FEED_IMPORT_DONE | Second run: 0 inserted, 0 updated, 40 skipped, 2 rejected
```

**Open:** **R-109** manual; cloud role passwords per MANUAL-STEPS.

---

## C — M9 Hardening (R-127–R-130)

**Built:** CORS tests (`test_cors.py`); `.gitleaks.toml` + `make secrets-check`; `.gitignore` for `.env`, `*.pem`, `*.key`; `scripts/run-tests.sh` + `make test` (prepares `medassist_test`, local Supabase reset, full gate); webhook replay fixtures + `tests/test_webhook_replay.py`; WhatsApp/no-reply tests; `scheduler_env.py` + `test_scheduler_lock.py` (advisory lock + pytest-only skip); SSE LISTEN thread join/teardown; Playwright `e2e/full-journey.spec.ts`; `docs/DEMO-SCRIPTS.md`; root `README.md` (§9.6 + CI vs local note); CI jobs (backend, supabase-import, vitest, gitleaks).

**M8 carry-over:** `test_whatsapp_disabled.py` deletes `TKT-WA-*` rows; `test_mcp.py` uses `^TKT-[0-9]{6}$` (creates ticket on empty test DB when needed).

**Pre-M10 isolation (why Supabase reset, not import cleanup):** Feed import tests mutate `partner_products` / sync tables in ways that are awkward to reverse row-by-row; pgTAP expects seeded RLS fixtures. `run-tests.sh` runs `supabase db reset` + `set_local_role_passwords.sh` at the **start** of every `make test`, and **refuses** if `SUPABASE_DB_URL` / `SUPABASE_IMPORT_DB_URL` are not `127.0.0.1` or `localhost`. Backend pytest uses **`TEST_DATABASE_URL`** (`medassist_test`), migrated and seeded each run—never Docker API `medassist`.

**Advisory lock:** `NO_REPLY_ESCALATION_SKIP_LOCK` is honored only when `pytest` is loaded; API `lifespan` / `start_scheduler` raise a plain-English error if it is set outside pytest. Removed from `conftest`. Real lock tests run on `medassist_test` (`test_concurrent_no_reply_escalation_escalates_once`).

**Double `make test` (no manual reset between runs):**

| Run | backend pytest | pgTAP | vitest | Playwright |
|-----|----------------|-------|--------|------------|
| 1 | 111 passed, 1 skipped | 5 | 3 | 1 journey |
| 2 | 112 passed | 5 | 3 | 1 journey |

No SSE thread warning on either pytest run.

```
gitleaks detect --source .
```

**gitleaks not installed on this machine** — **MANUAL** step 9 in `docs/MANUAL-STEPS.md`.

**R-127–R-130 coverage:**

| Req | Evidence |
|-----|----------|
| R-127 | `test_cors.py`; `.gitleaks.toml`; `make secrets-check`; `.gitignore` |
| R-128 | `scripts/run-tests.sh`; `TEST_DATABASE_URL`; double `make test` table above |
| R-129 | `tests/test_webhook_replay.py` + fixtures; `idempotency_keys` via `test_replay_idempotency_key_blocks_duplicate_order` |
| R-130 | `docs/DEMO-SCRIPTS.md`; recording **MANUAL** (M10) |

**Open:** Install gitleaks locally for `make secrets-check`.

---

## C — M10 Demo videos (code/docs prep)

**Built (agent, no recording):**

- **Pytest skip fix (M9 carry-over):** On a dropped `medassist_test`, the lone skip was `tests/test_ai_provider.py::test_ticket_summary_no_snippets_clear_message` — `pytest.skip("no ticket without symptoms")` when seed has no tickets yet. Run 2 of `make test` often had tickets from Playwright, so the skip disappeared.
- **`backend/tests/seed_fixtures.py`** + updates to AI summary, logging, RAG call-script, MCP idempotency, and ambulance tests so backend pytest does **not** skip on fresh migrate+seed.
- **`tests/conftest.py`:** force `EMBEDDING_PROVIDER` / `CHAT_PROVIDER` = `fake` under pytest (override developer `.env` gemini) and clear settings/embedding caches.
- **README:** expanded **Quick start** (clean clone + `.env.example` only) and **Demo videos** table (9.4.1–9.4.3, kit mapping, `TODO-K3` link slots).
- **`docs/MANUAL-STEPS.md`:** single top-to-bottom checklist (keys → n8n → MCP → Supabase → REVIEW → gitleaks → record → K3 → `make test` → push/public).

**Checks (local, DB dropped first):**

```bash
docker compose exec -T db psql -U medassist -d postgres -c "DROP DATABASE IF EXISTS medassist_test;" -c "CREATE DATABASE medassist_test OWNER medassist;"
# then migrate + seed + pytest as in scripts/run-tests.sh backend section
```

```
112 passed in 25.14s
```

**Public-repo readiness (report only):**

| Check | Result |
|-------|--------|
| Fake data in seeds/fixtures | OK — `@no-email.invalid`, `+9198000001xx`, `@demo`; optional `vinay.customer@example.com` only if `DEMO_CUSTOMER_PHONE` set |
| `.env.example` vs `Settings` | OK — all `app/config.py` `Field(alias=…)` vars documented |
| TODO in user-facing docs | README still has `TODO-K3` (intentional until you paste URLs); no `FIXME` in `docs/` |
| `LICENSE` at repo root | **Missing** — add a license before public if you want one (agent did not add) |

**Left for Vinay (manual):**

1. `GEMINI_API_KEY` + `make reindex` when demoing Gemini (not required for `make test`).
2. n8n credentials, activate WF1, optional WhatsApp/Sheets/Telegram live creds.
3. Claude Desktop MCP config (gitignored).
4. Supabase cloud link + role passwords (if not laptop-only).
5. `schema_from_ai.sql` + `REVIEW.md` in a fresh chat.
6. `brew install gitleaks` → `make secrets-check`.
7. Record 9.4.1–9.4.3 per `docs/DEMO-SCRIPTS.md`; replace README `TODO-K3` with K3 URLs.
8. `make test` → commit → push → make repo public.
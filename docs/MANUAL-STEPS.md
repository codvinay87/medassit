# Manual steps (top → bottom)

One ordered checklist before public repo + demo videos. **Do not commit `.env` or real API keys.**

---

## 1 — Create `.env` from example

```bash
cd /path/to/MedAssist
cp .env.example .env
```

Edit `.env`: replace every `<PLACEHOLDER>` with local secrets (random strings). Align `DATABASE_URL`, `TEST_DATABASE_URL`, and `POSTGRES_PASSWORD`.

**Success:** `grep -c PLACEHOLDER .env` is `0` (or only values you intentionally keep as placeholders).

**Expected:** no error when sourcing `.env`.

---

## 2 — Gemini API key (optional for laptop demo)

If you want **Gemini** for live API (default in `.env.example`):

1. Set `GEMINI_API_KEY` in `.env` (Google AI Studio).
2. Keep `EMBEDDING_PROVIDER=gemini` and `CHAT_PROVIDER=gemini`.

For **Ollama-only** (no Gemini key): set `EMBEDDING_PROVIDER=ollama`, `CHAT_PROVIDER=ollama` (Compose passes these to the API).

```bash
docker compose up -d
curl -s http://localhost:8000/healthz
```

**Success:** `{"status":"ok","db":"ok"}`.

**Expected log:** no `GEMINI_API_KEY is missing` on API startup.

---

## 3 — Reindex doc library (after changing embedding provider)

```bash
make reindex
```

**Success:** printed stats include `embedding_model` matching your active provider (e.g. `text-embedding-004` or `nomic-embed-text`).

**Expected log line:** `reindex complete:` with `updated_chunks` ≥ 0.

---

## 4 — Boot stack (first time or after clone)

```bash
./scripts/startup.sh
```

**Success:** ends with `Seed complete (idempotent).`

**Expected:** `curl -s http://localhost:8000/healthz` → `"status":"ok"`.

---

## 5 — n8n encryption key + workflows

1. Ensure `N8N_ENCRYPTION_KEY` in `.env` is 32+ random characters.
2. Open `http://localhost:5678`, finish owner setup.
3. Add **Header Auth** credential value = `N8N_INBOUND_TOKEN` from `.env`.
4. Strip-check exports:

```bash
pytest n8n/scripts/test_strip_credentials.py -q
```

5. Import `n8n/workflows/WF1-checkin.json`, `WF2-reply-router.json`, `WF3-sheets-mirror.json`, `WF-ERR-error.json`.
6. **Activate WF1** (and WF2–WF-ERR when testing those flows). Set WF1 **Wait** to **1** minute for demos (`CHECKIN_WAIT_MINUTES=1` in `.env`).

**Success:** WF1 shows **Active**; strip test **passed**.

**Expected log (backend, after call complete):** `CHECKIN_TIMER_STARTED` with check-in code `MA-XXXX`.

---

## 6 — Claude Desktop + MCP Inspector

See `mcp_server/README.md`. Point `MCP_DATABASE_URL` at local `mcp_user`. Set `GEMINI_API_KEY` in MCP `env` only if providers are `gemini`; use `fake`/`ollama` otherwise.

```bash
cd mcp_server
npx @modelcontextprotocol/inspector ../backend/.venv/bin/python server.py
```

**Success:** Inspector lists **4** tools.

**Expected:** `create_automation_ticket` succeeds for a seeded order (stderr logs only).

---

## 7 — Supabase local (feed + pgTAP)

```bash
supabase start
supabase db reset
bash supabase/scripts/set_local_role_passwords.sh
```

Set in `.env` (local):

- `SUPABASE_DB_URL=postgresql+psycopg://serendy_app:serendy_app_local@127.0.0.1:54322/postgres`
- `SUPABASE_IMPORT_DB_URL=postgresql+psycopg://serendy_importer:serendy_importer_local@127.0.0.1:54322/postgres`

```bash
supabase test db
```

**Success:** `Result: PASS` (5 tests).

**Expected log:** `Serendy role passwords applied (serendy_app / serendy_importer).`

---

## 8 — Supabase cloud link + role passwords (optional cloud demo)

```bash
supabase login
supabase link
supabase db push
```

In Supabase SQL editor (cloud), set login passwords:

```sql
ALTER ROLE serendy_app WITH LOGIN PASSWORD '<strong-secret>' NOINHERIT NOBYPASSRLS;
ALTER ROLE serendy_importer WITH LOGIN PASSWORD '<strong-secret>';
```

Update `.env` `SUPABASE_DB_URL` / `SUPABASE_IMPORT_DB_URL` with those credentials (not committed).

**Success:** `supabase test db` against linked project passes; `/feed` returns area-scoped rows.

---

## 9 — AI schema artifact + REVIEW (R-109)

In a **new Cursor chat** (no `@` repo files): generate `supabase/ai-generated/schema_from_ai.sql` per PLAN §9.5; save **unedited** AI output.

Then write `supabase/REVIEW.md` critiquing that file (line refs, risks, fixes).

**Success:** both files exist in repo; REVIEW references the AI SQL by line.

---

## 10 — gitleaks

```bash
brew install gitleaks   # or your package manager
make secrets-check
```

**Success:** exit code `0`.

**Expected:** `no leaks found` (or gitleaks equivalent clean summary).

---

## 11 — Record demo videos (M10)

Set `CHECKIN_WAIT_MINUTES=1` in `.env`. Follow [`docs/DEMO-SCRIPTS.md`](DEMO-SCRIPTS.md) §9.4.1–9.4.3 (fake users only; no secrets on screen).

**Success:** three recordings on disk; scripts’ expected log lines visible in each.

**Expected log examples:** `ORDER_PLACED`, `ALERT_SENT`, `CHECKIN_TIMER_STARTED`, `FEED_IMPORT_DONE`, MCP tool JSON (no tokens).

---

## 12 — Paste K3 links in README

Replace each `TODO-K3` in README **Demo videos** with public Loom/YouTube URLs.

**Success:** links open in incognito.

---

## 13 — Final test gate

```bash
make test
```

**Success:** summary line like `112 passed` for backend pytest, pgTAP 5, Vitest 3, Playwright 1 journey.

**Expected:** `Pass counts: backend pytest=112, supabase pgTAP=5, vitest=3, playwright=1 journey`

---

## 14 — Commit, push, make repo public

You own git. After `make secrets-check` and `make test` are green:

```bash
git add -A && git commit -m "M10: demo docs and video placeholders"
git push
```

Make the GitHub repo **public** only after gitleaks is clean and `.env` was never committed.

**Success:** README demo links and CI badge (if any) work for anonymous viewers.
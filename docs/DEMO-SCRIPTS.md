# Demo scripts (PLAN §9.4)

Use **fake data only**. Set `CHECKIN_WAIT_MINUTES=1` in `.env` before timed demos. Do **not** use stage/prod env. Real email/push only to you or seeded test users.

Prerequisites: `./scripts/startup.sh` finished; n8n workflows imported and active (`docs/MANUAL-STEPS.md` §3); optional `WHATSAPP_ENABLED=true` for live WhatsApp.

---

## 9.4.1 Autostep — 3-minute Loom (“I built all of this”)

**Env:** `CHECKIN_WAIT_MINUTES=1`, `EMBEDDING_PROVIDER=fake` or local Ollama.

| Step | Action | Expected logs / UI |
|------|--------|-------------------|
| 1 | Intro on camera | — |
| 2 | Customer login `customer1@no-email.invalid` / `demo-password` → Shop → Place insulin order | API: `ORDER_PLACED`, `LIFE_SAVING_DETECTED`, `ALERT_SENT` |
| 3 | Open **Alerts** as `support@demo` | SSE updates; alert card with order no, customer, medicines |
| 4 | Claude Desktop: `list_tasks`, `search_docs` (insulin), `create_automation_ticket` for a seeded order, `get_task_cost` | MCP stderr only; tools return JSON |
| 5 | **Calls** → start call → log symptom → stream snippets | `CALL_STARTED`, `SYMPTOM_STREAM_STARTED`, `SYMPTOM_STREAM_DONE` (citations only) |
| 6 | Terminal: `make test` (or `cd backend && pytest tests/test_webhook_replay.py -q`) | pytest passed lines |
| 7 | Close + repo link | — |

---

## 9.4.2 DPDA Growth — 2-minute Loom (n8n)

**Env:** `CHECKIN_WAIT_MINUTES=1`, n8n on `http://localhost:5678`.

| Step | Action | Expected logs / UI |
|------|--------|-------------------|
| 1 | Narrate self-hosted n8n | — |
| 2 | Complete a call for a delivered life-saving order (support user) | `CALL_COMPLETED`, `CHECKIN_TIMER_STARTED`, outbox `checkin.start` |
| 3 | Wait **1 minute** (WF1 Wait node) | WF1 execution: Scrub → Wait → parallel Telegram + Gmail (`CHECKIN_SENT` per channel); WhatsApp skipped if `WHATSAPP_ENABLED=false` |
| 4 | Reply `3` + session code on a test channel (or WF2 test payload) | `REPLY_RECEIVED`, `TICKET_ESCALATED` |
| 5 | Break WhatsApp credential (copy) → re-trigger check-in | `CHECKIN_SEND_RETRY` ×3, then `CHECKIN_SEND_FAILED`, `N8N_WORKFLOW_FAILED`; Telegram/Gmail still deliver |
| 6 | Show `n8n/workflows/` + `pytest n8n/scripts/test_strip_credentials.py -q` | strip test green; JSON has no live secrets |

**Simulate order without UI:**

```bash
CHECKIN_WAIT_MINUTES=1 python scripts/simulate_orders.py --life-saving
```

Expect webhook `202` and dashboard alert within a few seconds.

---

## 9.4.3 Serendy — 2–3 minute video

**Env:** Supabase CLI local; no `CHECKIN_WAIT_MINUTES` required for DB portions.

| Step | Action | Expected logs / UI |
|------|--------|-------------------|
| 1 | `supabase db reset` from repo root | `Finished supabase db reset.` |
| 2 | `bash supabase/scripts/set_local_role_passwords.sh` | `Serendy role passwords applied` |
| 3 | `supabase test db` | `Result: PASS` (5 tests) |
| 4 | Two users in different areas on `/feed` | Each sees only their area’s items |
| 5 | `cd backend && .venv/bin/python ../supabase/import/import_feed.py` twice | First: `FEED_IMPORT_DONE` with inserts; second: `0 inserted, 0 updated, N skipped` |
| 6 | Import `sample_feed_bad_rows.json` (per importer CLI/help) | `FEED_ROW_REJECTED` for invalid rows; valid rows imported |
| 7 | Walk through `supabase/REVIEW.md` (after you generate `schema_from_ai.sql`) | **Manual** — see `docs/MANUAL-STEPS.md` |

**Pytest import gate:**

```bash
pytest supabase/tests/test_import_feed.py -q
```

Expect `3 passed`.

---

## Recording note

These steps are for **rehearsal and manual recording (M10)**. Cursor does not record video in M9.
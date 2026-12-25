# MedAssist build plan (PLAN.md)

**Repo root:** `/Users/vinaysinghania/Downloads/MedAssist` (greenfield today: only [`docs/`](docs/) with master PDF and [`docs/ui/`](docs/ui/)).

**Master doc:** [`docs/Copy of Freelance Application Kits – Dec 2026.pdf`](docs/Copy%20of%20Freelance%20Application%20Kits%20%E2%80%93%20Dec%202026.pdf) (Tab 1 = Sections 0–9; Tab 2 = Section 10). UI reference: [`docs/ui/UI Designs/`](docs/ui/UI%20Designs/) (`login`, `shop`, `orders`, `check_in`, `area_feed`, `8.2_live_alerts` … `8.9_store_operator`, plus [`medquick_clinical_design_system.md`](docs/ui/UI%20Designs/medquick_clinical_design_system.md)).

---

## WHAT WE'RE BUILDING

MedAssist is a **Blinkit-style medical support demo**: a customer places a medicine order on a small web shop; if the order includes a **life-saving** SKU, medical support gets a **live alert**; after delivery the agent runs a **cited call script** (RAG over public labels); **starting the call** opens a **ticket** (symptoms logged during the call); **completing the call** schedules the **30-minute check-in** sent in parallel on WhatsApp, Telegram, and Gmail via **n8n**; the customer replies **1 / 2 / 3** (or free text on channels for “other”); reply **3** escalates until an agent **verifies and books** an ambulance; the **nearest free driver** is auto-assigned and simulates arrival in 10 seconds; every status change mirrors to **Google Sheets**; an **MCP server** lets Claude Desktop list tasks, costs, open tickets, and search docs; a **Serendy-style area feed** lives in **Supabase** and is read only through the backend with RLS. Everything is fake data, laptop Docker Compose, demo disclaimers everywhere.

### Demo-story walkthrough (happy path + ambulance branch)

```mermaid
sequenceDiagram
  participant Cust as CustomerWeb
  participant API as FastAPI
  participant DB as Postgres_pgvector
  participant SSE as MedicalDashboard_SSE
  participant Agent as MedicalSupport
  participant N8N as n8n_WF1_WF2_WF3
  participant Chan as WhatsApp_Telegram_Gmail
  participant Drv as AmbulanceDriverWeb

  Cust->>API: POST /api/v1/orders (insulin, Idempotency-Key)
  API->>DB: wallet debit FOR UPDATE, order.placed
  API->>SSE: alert.created (life-saving)
  Agent->>SSE: sees CALL_NOW after delivered
  Agent->>API: POST calls/start → ticket OPEN (idempotent)
  Agent->>API: symptoms on ticket during call
  Agent->>API: POST calls/complete → check-in SCHEDULED, outbox
  API->>N8N: outbox checkin.start → WF1 Wait 30m
  N8N->>API: GET /internal/checkins/{id} (X-Internal-Token)
  N8N->>Chan: parallel sends (scrubbed text)
  N8N->>API: POST /webhooks/n8n/checkin-sent
  Chan->>N8N: inbound reply "3 MA-XXXX"
  N8N->>API: POST /webhooks/n8n/reply
  API->>DB: ticket ESCALATED
  Agent->>API: POST tickets/.../ambulance-requests (verified)
  API->>Drv: assign nearest driver
  Drv->>API: POST ambulance-requests/{id}/status en_route
  API->>DB: after 10s ARRIVED → handed_over → ticket closes path
```

1. **Customer** logs in, sees wallet **₹1,000**, buys **insulin** from Shop → `ORDER_PLACED`, `LIFE_SAVING_DETECTED`, `ALERT_SENT`.
2. **Rider** (or simulator) marks **delivered** → alert **Call now**, call task **PENDING**.
3. **Agent** opens call screen, **starts call** → ticket **OPEN**; general steps + **RAG pointers**; logs symptom on that ticket → streamed **snippets only**; **completes call** → check-in **MA-7F3K**, `CHECKIN_TIMER_STARTED` in n8n.
4. After wait, **check-in** arrives on three channels → `CHECKIN_SENT`, ticket **CHECKIN_SENT**.
5. Customer replies **3** on WhatsApp → `REPLY_RECEIVED`, `TICKET_ESCALATED`; agent verifies and **Book ambulance** → `AMBULANCE_VERIFIED`, `DRIVER_AUTO_ASSIGNED`.
6. Driver **Start session** → `AMBULANCE_EN_ROUTE`, then simulated `AMBULANCE_ARRIVED`, `AMBULANCE_HANDED_OVER`, ticket completes.

(Alternate demos: reply **1** closes ticket; **no reply 60m** → `NEEDS_CALLBACK`; broken WhatsApp credential → retries then `WF-ERR` + Sync logs.)

---

## REQUIREMENTS CHECKLIST

Format: `- [ ] **R-###**` — testable statement — tag `[section]` or `[O#]`.

### Cross-cutting (explicit)

- [x] **R-001** — Cursor/agent runs **no git** commands — evidence: session (no git) (branch, commit, push, stash); Vinay owns all git. `[0]`, `[9.7]`
- [x] **R-002** — Secrets exist **only** in `.env` — evidence: `.env` gitignored; `JWT_SECRET` not in code (git-ignored) and n8n credential store; never in code, commits, or logs. `[4.10]`, `[9.2]`
- [x] **R-003** — [`.env.example`](.env.example) is **add-only** — evidence: file created with `# … Empty: … Expects:` lines: every var has `# <what>. Empty: <effect>. Expects: <values>` with `<PLACEHOLDER>` values. `[4.10]`, `[10.0]`
- [x] **R-004** — Seed/demo data uses **fake** people only — evidence: `scripts/seed.py` (`@no-email.invalid`, `+9198000001xx`) (`example.com`, `+9198000000xx`, `@no-email.invalid`); Vinay’s real phone only in `DEMO_CUSTOMER_PHONE` env. `[7 B4]`, `[9.3]`
- [ ] **R-005** — Access + refresh tokens live **in memory** on web; sent as `Authorization: Bearer`; on **401**, refresh **once** via `POST /api/v1/auth/refresh` then retry; else `/login`; **no cookies**. `[4.1]`, `[10.8 H2]`
- [ ] **R-006** — Client-side **route guard** per role; no Next.js middleware for roles; rider cannot open `/alerts`. `[10.8 H2]`
- [ ] **R-007** — **Refresh** control never reloads page; shows `Updated <time> IST`; all displayed times **IST**. `[8 shared]`, `[10.8 H2]`
- [ ] **R-008** — Money stored as **integer paise**; UI shows **₹**; wallet updates use `SELECT ... FOR UPDATE`. `[5.2]`, `[10.8 H5]`
- [ ] **R-009** — `Idempotency-Key` on `POST /api/v1/orders` and ambulance booking; double-click harmless. `[4.8]`, `[10.8 H3]`
- [ ] **R-010** — `GET /api/v1/stream/alerts` streams **dashboard events** (alerts/tickets/ambulance); reconnect with **backoff**; `Last-Event-ID` replay 10 minutes. **Symptom** `POST .../symptoms/stream` streams **retrieved snippets with citations only** (no AI prose). `[4.4]`, `[4.1.3]`, `[10.8 H3]`
- [ ] **R-011** — Every screen: **loading**, **empty**, **error** states; errors plain English + `request_id`. `[4.9]`, `[2.1.2]`
- [x] **R-012** — Logs: IST timestamp, level, **UPPER_SNAKE** code — evidence: `backend/app/core/logging.py`; `test_logging.py`, plain message, `request_id`; never passwords, tokens, OTPs, full phones, message bodies. `[2.7]`, `[9.3]`
- [x] **R-013** — Implement **only** endpoints listed in this checklist — evidence: M1 routes `auth`, `me`, `alerts`, `healthz` only (plus doc health/internal/webhooks); no invented routes. `[4.1]`
- [x] **R-014** — Run **format** only on touched files — evidence: M1 new files only; where doc says tests-first, write tests before implementation. `[10.0]`
- [x] **R-015** — [`scripts/startup.sh`](scripts/startup.sh) safe to run **twice** — evidence: `users 20->20 wallets 1000000->1000000` (same row counts and wallet balances). `[7 B4]`, `[9.4]`
- [x] **R-134** — Every API error returns `{"error":{"code","message","request_id"}}`; — evidence: `test_login_failed` asserts `request_id` use standard **401** (unauthenticated), **403** (forbidden role), **404** (not found), **422** (validation) unless the doc names a specific code. `[4.1]`
- [ ] **R-135** — Web app never stores tokens in **localStorage** or **sessionStorage**. `[10.8 H2]`
- [ ] **R-136** — Live streams (alerts SSE, symptom matches) use **`fetch` streaming** with `Authorization: Bearer`; never browser **EventSource** (cannot send Bearer). `[10.8 H3]`
- [ ] **R-137** — A **full page reload** clears in-memory tokens and sends the user to login; that is intentional. `[4.1]`
- [ ] **R-138** — Shared top-bar **RefreshButton**: TanStack Query `refetch` plus SSE reconnect; never `window.location.reload` or `router.refresh`; Vitest proves behavior (H2 tests). `[10.8 H2]`
- [ ] **R-139** — **Full phone** and **full delivery address** shown unmasked to **medical_support**, assigned **rider**, and assigned **ambulance_driver** (fake demo data only). `[NFR-03]`, `[9.3]`
- [x] **R-140** — Life-saving alert cards include customer name, full phone, full address, order number, medicine names and qty, placed time, delivery status. — evidence: `list_alerts_for_dashboard` in `services/alerts.py`
- [x] **R-141** — Every ticket status change appends one **`ticket_events`** row (who, from, to, when, why) via `transition()`. — evidence: `ticket_state.py` `transition()` INSERT `[NFR-05]`, `[4.6]`
- [ ] **R-142** — Medical UI: keyboard shortcuts on call screen; red/amber/green status always has a **text label**; **Book ambulance** stays visible on **ESCALATED** tickets. `[NFR-06]`, `[8.3]`
- [ ] **R-143** — Footer and every outbound customer message include: **"Demo only. In an emergency call 112."** `[NFR-10]`
- [x] **R-144** — Outbox sender: **5 s, 30 s, 2 min, 10 min** backoff; **5 s** HTTP timeout to n8n; **never** call n8n inside a DB transaction. — evidence: `outbox.py` `[4.8]`, `[4.9]`
- [x] **R-145** — Postgres `NOTIFY` payload carries **only** `dashboard_events.id`; — evidence: `emit_dashboard_event` + `test_notify_carries_only_dashboard_event_id` SSE handler loads the row by id. `[4.4]`
- [x] **R-146** — No-reply timeout job has a **single owner** (one uvicorn worker or Postgres **advisory lock**). — evidence: `scheduler.py` `pg_try_advisory_lock` `[10.5 E10]`
- [x] **R-147** — Check-in `session_code` generation **retries on unique violation**. — evidence: `checkins.py` `schedule_checkin` `[10.5 E3]`
- [ ] **R-148** — Ambulance auto-assign: **haversine** distance from `driver_locations.last_lat/last_lon` to order delivery **lat/lon**; **no PostGIS**. **Free driver** = `ambulance_driver` role user with a `driver_locations` row and **no** `ambulance_requests` in **`REQUESTED|ASSIGNED|EN_ROUTE|ARRIVED`**. `[10.6 F1]`
- [ ] **R-149** — [`scripts/simulate_drivers.py`](scripts/simulate_drivers.py) updates each driver’s `last_lat/last_lon` on a timer. `[7 C2]`
- [ ] **R-150** — `backend/app/config.py` (Settings) **never defines or reads** `SUPABASE_IMPORT_DB_URL`; pytest asserts it is absent. `[10.9 I3]`
- [ ] **R-151** — WF1 check-in message text lists options **1–3** plus **"4 = Other help"** for WhatsApp/Telegram/Gmail (web check-in still has three buttons per O2). `[4.3.1]`, OPEN QUESTIONS

### Functional requirements (FR)

- [x] **R-016** — `POST /webhooks/orders` — evidence: `test_webhook_duplicate_event`, `test_webhook_bad_signature` accepts `order.placed|delivered|cancelled`, HMAC raw body, idempotent `event_id`. `[FR-01]`, `[4.2.1]`
- [x] **R-017** — Life-saving order creates alert; SSE to medical support **within 2s**. — evidence: `test_sse_stream_alert_within_two_seconds` (stream + measured latency; also `test_sse_replay_includes_alert_after_webhook`) `[FR-02]`, `[FR-03]`
- [x] **R-018** — Delivered → alert **CALL_NOW** + `calls` PENDING. — evidence: `test_delivered_twice_one_call_row` `[FR-04]`
- [x] **R-019** — Call script: general steps + ≥3 cited pointers per life-saving medicine. — evidence: `test_call_script_pointers` `[FR-05]`, `[4.1.2]`
- [x] **R-020** — Symptom log + `/symptoms/stream`: snippets + citations only, no LLM advice. — evidence: `test_symptom_stream_snippets_only` (SSE `match` events with `url`/`source_title`; no LLM) `[FR-06]`
- [ ] **R-021** — **Call start** opens ticket (see DECIDED); **call complete** schedules check-in on the existing ticket (except `not_reachable` → NEEDS_CALLBACK, no check-in); complete does **not** create the ticket. `[FR-07]`, `[4.1.1]`, DECIDED
- [ ] **R-022** — n8n WF1: wait, re-check internal, parallel tri-channel send, report `checkin-sent`. `[FR-08]`, `[4.3.1]`
- [ ] **R-023** — WF2 routes inbound to `POST /webhooks/n8n/reply`; match code or single open check-in per sender. `[FR-09]`, `[4.2.4]`
- [ ] **R-024** — Parser: 1→ALL_GOOD close; 3→ESCALATED (no auto-book); 2 or OTHER(4)→NEEDS_CALLBACK; 60m no reply→NEEDS_CALLBACK. `[FR-10]`, `[4.6]`
- [ ] **R-025** — Agent Book ambulance after verify; auto nearest driver; driver en_route; ARRIVED after `AMBULANCE_ARRIVAL_SIM_SECONDS`. `[FR-11]`
- [ ] **R-026** — Ticket status changes → outbox → WF3 Sheets upsert one row per ticket. `[FR-12]`
- [ ] **R-027** — n8n failure → WF-ERR → Telegram+Gmail alert + `sync_logs` (+ backend error webhook). `[FR-13]`
- [ ] **R-028** — MCP four tools with Section 4.5 schemas; stderr logging only. `[FR-14]`, `[4.5]`
- [ ] **R-029** — `task_costs` rows for outbound messages, embeddings, n8n executions. `[FR-15]`
- [x] **R-030** — Six roles; server enforces on every route. — evidence: `test_alerts_rbac` (M1/M2); more routes in later milestones
- [ ] **R-031** — Admin: users/roles, medicines, docs upload/reindex, sync logs (+ reprocess per O6). `[FR-17]`
- [ ] **R-032** — Rider deliveries + idempotent delivered. `[FR-18]`
- [ ] **R-033** — Store operator orders + packed/handed_to_rider. `[FR-19]`
- [ ] **R-034** — Serendy feed area-scoped, RLS, import idempotent, REVIEW.md. `[FR-20]`, `[5.5]`

### REST API (each endpoint)

**Auth / me**

- [x] **R-035** — `POST /api/v1/auth/login` — evidence: `test_login_ok`, `test_login_failed` — roles: anyone — returns access JWT (15m) + refresh; **pwdlib[bcrypt]** + **PyJWT**; errors `LOGIN_FAILED` **401** — not idempotent. `[4.1]`, OPEN QUESTIONS
- [x] **R-036** — `POST /api/v1/auth/refresh` — evidence: `test_refresh_token`, `test_refresh_rejected` — anyone — new access JWT; `TOKEN_REFRESH_REJECTED` 401 — not idempotent. `[4.1]`
- [x] **R-037** — `GET /api/v1/me` — evidence: `test_me_ok`, `test_me_requires_auth` — any authenticated — user + roles — 401 if missing token. `[4.1]`

**Customer shop / wallet / feed**

- [ ] **R-038** — `GET /api/v1/catalog` — customer — medicine list + prices — 403 wrong role. `[4.1]`
- [ ] **R-039** — `POST /api/v1/orders` — customer — **Idempotency-Key** required — one DB transaction: **`SELECT ... FOR UPDATE`** on wallet, debit **exact paise**, insert order + `wallet_transactions` — **402** `INSUFFICIENT_BALANCE` writes **nothing** — same key returns same result — parallel orders cannot overspend (integration test). `[4.1]`, `[4.8]`, **M6b**
- [ ] **R-040** — `GET /api/v1/me/wallet` — customer — balance + transactions. `[4.1]`
- [ ] **R-041** — `GET /api/v1/me/orders` — customer — own orders. `[4.1]`
- [ ] **R-042** — `GET /api/v1/feed?tab=trending|new|saved` — customer — via `SUPABASE_DB_URL` + claims — 403 wrong role. `[4.1]`, `[4.7]`
- [ ] **R-043** — `POST /api/v1/feed/items/{id}/save` — customer — idempotent save. `[4.1]`
- [ ] **R-044** — `DELETE /api/v1/feed/items/{id}/save` — customer — unsave. `[4.1]`
- [ ] **R-045** — `GET /api/v1/checkins/by-code/{code}` — **customer only, own check-in only** — returns `{id, status, ticket_id, expires_at}` — else **404** `CHECKIN_NOT_FOUND` *(plan decision, not named in doc)*; logs `CHECKIN_CODE_LOOKUP` / `CHECKIN_CODE_NOT_FOUND` (WARN). `[O1]`
- [ ] **R-046** — `POST /api/v1/checkins/{id}/reply` — customer owns check-in — body choice 1|2|3 — same parser/service as n8n — a second reply to an already **REPLIED** check-in returns the **stored result** (no new action); writes a **`messages`** row with **`channel` = `web`** (see DECIDED). `[4.1]`, `[O2]`, `[10.8 H5]`

**Medical support / shared**

- [ ] **R-047** — `POST /api/v1/tickets/{id}/summary` — medical_support, admin — optional stretch — Ollama `SUMMARY_MODEL`, citations only — **403** others — if no snippets, return a **clear message** and **no summary** (not HTTP 503). `[4.1]`, `[10.8b]`
- [x] **R-048** — `GET /api/v1/alerts?status=NEW,CALL_NOW` — evidence: `test_alerts_rbac`; `list_alerts_for_dashboard` (R-140 fields) — medical_support, admin. `[4.1]`
- [x] **R-049** — `GET /api/v1/stream/alerts` — evidence: `backend/app/api/v1/stream.py` (keepalive, replay, LISTEN); `test_sse_replay_includes_alert_after_webhook` — medical_support, admin — SSE — `X-Accel-Buffering: no` — keepalive 15s. `[4.4]`
- [ ] **R-050** — `GET /api/v1/orders/{order_id}` — medical_support, admin, store_operator (own store). `[4.1]`
- [x] **R-051** — `GET /api/v1/orders/{order_id}/call-script` — evidence: `test_call_script_pointers` — medical_support. `[4.1.2]`
- [ ] **R-052** — `POST /api/v1/calls/{call_id}/start` — medical_support — marks call **IN_PROGRESS**, creates **ticket** status **OPEN** (linked to call + order), returns **`ticket_id`**; **idempotent** (second start returns the same ticket). `[4.1]`, DECIDED
- [ ] **R-053** — `POST /api/v1/calls/{call_id}/complete` — medical_support — uses ticket from start; accepts **`symptom_ids`**; creates check-in + **outbox** row (or NEEDS_CALLBACK if `not_reachable`, no check-in); does **not** create the ticket — **409** `CALL_ALREADY_COMPLETED`. `[4.1.1]`, DECIDED
- [x] **R-054** — `POST /api/v1/tickets/{ticket_id}/symptoms` — evidence: `test_symptom_logged` (`SYMPTOM_LOGGED`) — medical_support — JSON log. `[4.1]`
- [x] **R-055** — `POST /api/v1/tickets/{ticket_id}/symptoms/stream` — evidence: `test_symptom_stream_snippets_only` — medical_support — SSE snippets only. `[4.1.3]`
- [x] **R-056** — `GET /api/v1/tickets` — evidence: `backend/app/api/v1/tickets.py` + `app/services/tickets.py` — medical_support, admin — filters status, assigned_to, date. `[4.1]`
- [x] **R-057** — `GET /api/v1/tickets/{ticket_id}` — evidence: same (timeline/messages/costs) — **404** `TICKET_NOT_FOUND`. `[4.1]`
- [ ] **R-058** — `POST /api/v1/tickets/{ticket_id}/transition` — medical_support, admin — state machine — **409** `INVALID_TRANSITION` *(plan decision, not named in doc)*. `[4.6]`
- [ ] **R-059** — `POST /api/v1/tickets/{ticket_id}/ambulance-requests` — medical_support — **Idempotency-Key** — auto-assign driver — 409 if no driver (ticket stays ESCALATED). `[4.1]`, `[10.6 F1]`
- [x] **R-060** — `GET /api/v1/search-docs` — evidence: `test_search_insulin_storage` — medical_support, admin — same as MCP search. `[4.1]`

**Ambulance driver**

- [ ] **R-061** — `GET /api/v1/ambulance-requests?mine=true` — ambulance_driver. `[4.1]`
- [ ] **R-062** — `POST /api/v1/ambulance-requests/{id}/status` — assigned driver — `en_route` starts timer; `handed_over`, `cancelled`; not `arrived` (backend timer). `[4.1]`

**Rider / store**

- [ ] **R-063** — `GET /api/v1/deliveries?mine=true` — rider. `[4.1]`
- [ ] **R-064** — `POST /api/v1/deliveries/{id}/status` — rider — `picked_up|delivered` — delivered emits internal `order.delivered` once. `[4.1]`
- [ ] **R-065** — `GET /api/v1/store/orders` — store_operator. `[4.1]`
- [ ] **R-066** — `POST /api/v1/store/orders/{id}/status` — store_operator — `packed|handed_to_rider`. `[4.1]`

**Admin**

- [ ] **R-067** — `GET /api/v1/admin/users` — admin. `[4.1]`
- [ ] **R-068** — `POST /api/v1/admin/users` — admin — create demo user. `[4.1]`
- [ ] **R-069** — `PATCH /api/v1/admin/users/{id}` — admin — update profile fields. `[4.1]`
- [ ] **R-070** — `PUT /api/v1/admin/users/{id}/roles` — admin — **full role list replace** — removing own admin → **409** `CANNOT_REMOVE_OWN_ADMIN` *(plan decision, not named in doc)* — log `ROLES_UPDATED` (INFO) with admin id, target id, old+new roles; no audit table. `[O3]` (replaces doc PATCH roles)
- [ ] **R-071** — `GET /api/v1/admin/medicines` — admin. `[4.1]`
- [ ] **R-072** — `POST /api/v1/admin/medicines` — admin. `[4.1]`
- [ ] **R-073** — `PATCH /api/v1/admin/medicines/{id}` — admin — life-saving flag. `[4.1]`
- [ ] **R-074** — `GET /api/v1/admin/docs` — admin. `[4.1]`
- [ ] **R-075** — `POST /api/v1/admin/docs` — admin — multipart upload. `[4.1]`
- [ ] **R-076** — `POST /api/v1/admin/docs/{id}/reindex` — admin. `[4.1]`
- [ ] **R-077** — `GET /api/v1/admin/sync-logs` — admin — n8n + import failures. `[4.1]`
- [ ] **R-078** — `POST /api/v1/admin/sync-logs/{id}/reprocess` — admin — **only** `webhook_events` row status **FAILED** — re-run same processor — second call **409 `ALREADY_PROCESSED`** — logs `WEBHOOK_REPROCESSED`, `WEBHOOK_REPROCESS_FAILED` (ERROR). `[O6]`

**Health / webhooks / internal**

- [x] **R-079** — `GET /healthz` — evidence: `test_healthz`, `curl localhost:8000/healthz` — anyone — `{"status":"ok","db":"ok"}`. `[4.1]`
- [x] **R-080** — `POST /webhooks/orders` — simulator — HMAC — **401** bad sig — **202** duplicate — **409** `ORDER_NOT_PLACED` — evidence: `test_webhook_bad_signature`, `test_webhook_duplicate_event`, `test_delivered_before_placed`. `[4.2.1]`
- [ ] **R-081** — `GET /internal/checkins/{checkin_id}` — n8n — **`X-Internal-Token`** `hmac.compare_digest` — else 401 `WEBHOOK_REJECTED`. `[4.1]`, `[O4]`
- [ ] **R-082** — `POST /webhooks/n8n/checkin-sent` — n8n — internal token — idempotent on `provider_message_id`. `[4.2.3]`, `[O4]`
- [ ] **R-083** — `POST /webhooks/n8n/reply` — n8n — internal token — parser tests ≥20 cases. `[4.2.4]`, `[O4]`
- [ ] **R-084** — `POST /webhooks/n8n/error` — n8n WF-ERR — **`X-Internal-Token`** per O4 — validate Section **4.2.6** payload — write **`sync_logs`** — log **`N8N_WORKFLOW_FAILED`** then **`SYNC_LOG_WRITTEN`** — return **202**. Built in **M5**. `[4.2.6]`, `[O4]`

### Data model and migrations (main Postgres)

- [x] **R-085** — Alembic `0001_init`: — evidence: `0001_init.sql`; `alembic upgrade head` extensions `pgcrypto`, `citext`, `vector`; tables incl. **users/roles/orders/wallets**, **`tickets`**, **`calls`**, **`checkins`**, **`messages`** (`channel` includes **`web`** per DECIDED), **`symptom_logs`**, **`ambulance_requests`**, **`ticket_events`**, **`doc_sources`**, **`doc_chunks`**, **`task_costs`**, **`cost_rates`** (seed notional rates per 4.5), **`dashboard_events`**, **`webhook_events`**, **`outbox`**, **`sync_logs`**, **`driver_locations`**; HNSW on `doc_chunks.embedding vector(768)`. `[5]`, `[7 B3]`
- [x] **R-086** — `0002_seed_roles`: — evidence: `0002_seed_roles.py`; 6 roles in DB six role codes seeded. `[5.1]`
- [ ] **R-087** — `0004_mcp_user` (renumbered from draft `0005_mcp_user`): role `mcp_user` grants per **O5** + amendment; password from env **`MCP_USER_PASSWORD`** at migrate time (demo value in `.env.example` only). `[O5]`
- [ ] **R-088** — Ticket status changes only via `transition()` in [`app/domain/ticket_state.py`](backend/app/domain/ticket_state.py). `[4.6]`
- [ ] **R-089** — Partial unique `uq_tickets_open_per_order_type`; check-in codes `MA-XXXX` charset. `[5.3]`
- [ ] **R-090** — `webhook_events.event_id` unique; processing failed still 202. `[4.9]`

### n8n workflows

- [ ] **R-091** — WF1 node names match Section 4.3.1; Error Workflow = WF-ERR; retries 3; Header Auth. `[4.3]`
- [ ] **R-092** — WF1 Code node strips medicine names/area/notes before external send. `[4.2.2]`
- [ ] **R-093** — WF2 reply router → backend reply webhook. `[4.3.2]`
- [ ] **R-094** — WF3 Sheets mirror upsert not append-only duplicates. `[4.3.3]`
- [ ] **R-095** — WF-ERR alerts + posts error payload to backend. `[4.3.4]`
- [ ] **R-096** — After **`n8n/scripts/strip_credentials.py`** (built **M4**, test-first) runs clean, commit exports in [`n8n/workflows/*.json`](n8n/workflows/) with no secrets. `[4.11]`, `[9.4.2]`

### RAG (Ollama)

- [x] **R-097** — Corpus ≥10 markdown files with front matter `title, url, licence, medicine_sku`. — evidence: `scripts/docs_corpus/` (10 files); ingest stats `skipped_sources: 10` `[7 D1]`
- [x] **R-098** — Ingest: chunk ~800 tokens, embed `nomic-embed-text` 768d; second ingest 0 new embeddings. — evidence: `test_ingest_idempotent`; `make ingest` ×2 `inserted_chunks: 0` `[7 D2]`
- [x] **R-099** — Search cosine `<=>`, score floor 0.75, medicine filter optional. — evidence: `backend/app/rag/search.py` (`<=>`, `min_score` 0.75; `fake` provider uses 0 in tests) `[7 D3]`
- [x] **R-100** — `EMBEDDINGS_UNAVAILABLE` after 3 retries (tenacity). — evidence: `test_embeddings_unavailable` `[4.9]`

### MCP server

- [ ] **R-101** — FastMCP stdio; tools: `list_tasks`, `get_task_cost`, `create_automation_ticket`, `search_docs`. `[4.5]`
- [ ] **R-102** — `mcp_user`: **SELECT** on read tables; **INSERT** on `tickets`, `ticket_events`, `task_costs`, `outbox`; **no UPDATE/DELETE** — pytest proves UPDATE/DELETE fail. `[O5]`
- [ ] **R-103** — `create_automation_ticket` uses shared service + default idempotency `mcp:{order_no}:{type}:{date}`. `[4.5]`
- [ ] **R-104** — Connect via `MCP_DATABASE_URL` only. `[4.10]`

### Serendy (Supabase)

- [ ] **R-105** — Supabase migrations: **`serendy_app`** read-only, **NOINHERIT**, **NOBYPASSRLS**, not owner; **`serendy_importer`** only **INSERT/UPDATE** on feed tables; write policies **`TO serendy_importer`**; **`roles` migration before `rls_policies`**; feed API reads **`area_feed`** view; **no Supabase keys in the browser**. `[4.7]`, `[4.11]`, `[5.5]`
- [ ] **R-106** — pgTAP [`supabase/tests/rls.test.sql`](supabase/tests/rls.test.sql) policies per 4.7. `[10.9 I2]`
- [ ] **R-107** — `import_feed.py` idempotent `(partner_id, partner_sku)` + `content_hash`. `[10.9 I3]`
- [ ] **R-108** — Backend feed sets `request.jwt.claims` + `app.user_id` per transaction. `[4.7]`
- [ ] **R-109** — `REVIEW.md` critiques `ai-generated/schema_from_ai.sql` unedited. `[9.5]`

### Logging `[2.7]` (+ overrides)

Milestone ownership (see **EXPECTED LOG LINES PER FLOW** and **BUILD ORDER**):

- [x] **R-110** — **M1:** `LOG_FORMAT` / `LOG_LEVEL`; — evidence: `test_logging.py` (`test_log_event_format_text`, `test_caplog_authenticated_log_line_includes_req_id`), `test_request_id_header` **`X-Request-ID`** middleware. `[2.7.1]`
- [x] **R-111** — Emit Flow **1–10** lines in the milestone that builds that flow — evidence: M1 Flow 6 via `test_login_ok` (LOGIN_OK), `test_login_failed` (LOGIN_FAILED), `test_refresh_token` (TOKEN_REFRESHED), `test_refresh_rejected` (TOKEN_REFRESH_REJECTED) (tables below). `[2.7.3]`
- [ ] **R-112** — **M4:** O1 `CHECKIN_CODE_LOOKUP`, `CHECKIN_CODE_NOT_FOUND`. `[O1]`
- [ ] **R-113** — **M6b:** O3 `ROLES_UPDATED`. `[O3]`
- [ ] **R-114** — **M4:** O4 `WEBHOOK_REJECTED` on bad/missing `X-Internal-Token` on `/internal/*` and `/webhooks/n8n/*`. `[O4]`
- [ ] **R-115** — **M5:** O6 `WEBHOOK_REPROCESSED`, `WEBHOOK_REPROCESS_FAILED`. `[O6]`

### Environment variables `[4.10]` (each documented in `.env.example`)

- [x] **R-116** — `DATABASE_URL` — evidence: `.env.example`
- [x] **R-117** — `MCP_DATABASE_URL` — evidence: `.env.example`
- [x] **R-118** — `JWT_SECRET`, `JWT_EXPIRES_MINUTES`, `JWT_REFRESH_EXPIRES_MINUTES` — evidence: `.env.example`; `app/config.py`
- [x] **R-119** — `ORDER_WEBHOOK_SECRET`, `INTERNAL_TOKEN`, `N8N_BASE_URL`, `N8N_INBOUND_TOKEN` — evidence: `.env.example`
- [x] **R-120** — `CHECKIN_WAIT_MINUTES`, `NO_REPLY_TIMEOUT_MINUTES`, `AMBULANCE_ARRIVAL_SIM_SECONDS` — evidence: `.env.example`
- [x] **R-121** — `EMBEDDINGS_PROVIDER`, `EMBEDDINGS_BASE_URL`, `EMBEDDINGS_MODEL`, `EMBEDDINGS_DIM` — evidence: `.env.example`
- [x] **R-122** — `CORS_ORIGINS`, `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_DEMO_BANNER` — evidence: `.env.example`
- [x] **R-123** — `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` — evidence: `.env.example`
- [x] **R-124** — `N8N_ENCRYPTION_KEY`, `DB_TYPE`, `DB_POSTGRESDB_*`, `WEBHOOK_URL`, `GENERIC_TIMEZONE`, `TZ`, `BACKEND_URL`, `N8N_BLOCK_ENV_ACCESS_IN_NODE=false` — evidence: `.env.example`, `docker-compose.yml` (n8n + ollama services)
- [x] **R-125** — `SUPABASE_DB_URL`, `SUPABASE_IMPORT_DB_URL`, `FEED_SOURCE_URL` — evidence: `.env.example` (import URL not in Settings per R-150)
- [x] **R-126** — `LOG_FORMAT`, `LOG_LEVEL`, `SUMMARY_MODEL`, `DEMO_WALLET_START_PAISE`, `DEMO_CUSTOMER_PHONE`, `OLLAMA_MODELS` — evidence: `.env.example`

### Security, tests, demo

- [x] **R-127** — CORS only `http://localhost:3000`; — evidence: `app/main.py` `CORS_ORIGINS` default (gitleaks/CI in M9) gitleaks before push. `[9.2]`
- [ ] **R-128** — `make test` runs pytest (unit+integration+replay+MCP+import), Vitest, Playwright journey. `[9.1]`
- [ ] **R-129** — Webhook replay fixtures: duplicate, out-of-order, delivered-before-placed. `[9.1]`
- [ ] **R-130** — Demo scripts 9.4.1–9.4.3 recordable with `CHECKIN_WAIT_MINUTES=1`. `[9.4]`
- [ ] **R-131** — UI built from [`docs/ui/UI Designs/*/code.html`](docs/ui/UI%20Designs/) + design system (MedQuick Clinical). `[O7]`
- [ ] **R-132** — Check-in web UI: buttons **1 / 2 / 3 only**; no “Other” button (parser keyword/digit-4 fallback for channels only). `[O2]`
- [ ] **R-133** — No mobile native app in scope. `[O8]`

---

## DOC OVERRIDES (O1–O8)

| Override | What changes vs PDF |
|----------|---------------------|
| **O1** | Adds **R-045** `GET /api/v1/checkins/by-code/{code}`; check-in page flow lookup-then-`POST .../reply`; logs **R-112**. |
| **O2** | **R-132** — web check-in UI 3 buttons; doc Section 8.1 four-button Stitch prompt overridden for production UI. |
| **O3** | **R-070** `PUT .../roles` full replace; **409** self-demotion; **R-113**; replaces doc “POST/PATCH roles”. |
| **O4** | **R-081–R-084** require `X-Internal-Token` on all `/webhooks/n8n/*` and `/internal/*`; **R-114**; orders webhook keeps HMAC only. |
| **O5** | **R-087**, **R-102** — `mcp_user` INSERT on four tables; overrides **Section 10.7 G2** (outbox-only INSERT). **Amendment (M6):** also INSERT on **`checkins`** and **`idempotency_keys`** so `create_automation_ticket` can schedule CHECKIN (`schedule_checkin`) and store MCP idempotency responses without granting UPDATE. |
| **O6** | **R-078**, **R-115**, admin Sync logs Reprocess button on FAILED webhook rows only. |
| **O7** | **R-131** — faithful UI from `docs/ui/`. |
| **O8** | **R-133** — web only, no mobile app. |
| **O9** | **AI providers (M6b+)** — Replaces “Ollama only” for RAG + ticket summary: `CHAT_PROVIDER` / `EMBEDDING_PROVIDER` (`gemini` \| `ollama` \| `fake`); Gemini + Ollama via `backend/app/shared/ai/` (no direct vendor SDK elsewhere); `doc_chunks.embedding_model` + `make reindex`; fail-fast if provider config missing; costs keyed per provider/model in `cost_rates`. |
| **O10** | **WhatsApp off switch** — WhatsApp is built (WF1 **Send WhatsApp** node kept) but **disabled by default** (`WHATSAPP_ENABLED=false`, no test number). Backend adds `channels.whatsapp_enabled` to `checkin.start` outbox; WF1 runs the WhatsApp branch only when true; disabled path records `messages.status=skipped`, no `whatsapp_message` task cost, plain-English log “WhatsApp is disabled, check-in sent on Gmail and Telegram only”; no-reply / WF-ERR logic counts only enabled channels. |

---

## BUILD ORDER (milestones)

```mermaid
flowchart LR
  M1[M1_Infra_DB_Auth] --> M2[M2_Orders_SSE]
  M2 --> M3[M3_RAG]
  M3 --> M4[M4_Tickets_n8n]
  M4 --> M5[M5_Ambulance_Sheets_ERR]
  M5 --> M6[M6_MCP]
  M6 --> M6b[M6b_H_API]
  M6b --> M7[M7_Web_UI]
  M7 --> M8[M8_Feed_Supabase]
  M8 --> M9[M9_Hardening]
  M9 --> M10[M10_Demo_Videos]
```

| Milestone | Goal | R-items (summary) | Done when | Test commands |
|-----------|------|-------------------|-----------|---------------|
| **M1** | Compose, DB, seed, auth, shared, Makefile | R-001–R-015, R-035–R-037, R-085–R-086, R-110, **R-111** (each flow owned by milestone in log tables), R-116–R-126 (subset), R-134; [`backend/app/shared/`](backend/app/shared/) | `startup.sh` **twice** identical; **healthz** ok; **alembic upgrade → downgrade base → upgrade**; role 403/200; caplog passes | `./scripts/startup.sh`; `curl localhost:8000/healthz`; `cd backend && alembic upgrade head && alembic downgrade base && alembic upgrade head`; `uv run pytest tests/ -k "auth or logging" -q`; `make seed` |
| **M2** | Order webhook + live alerts | R-016–R-018, R-048–R-049, R-079–R-080, **R-140, R-145**; Flow **1** (partial), **10** (partial) | Simulator **202×2**; SSE alert **<2s**; **409** delivered-before-placed | `TOKEN=$(curl -s -X POST localhost:8000/api/v1/auth/login -H 'Content-Type: application/json' -d '{"email":"support@demo","password":"..."}' \| jq -r .access_token)`; `pytest tests/ -k webhook -q`; `python scripts/simulate_orders.py --scenario insulin`; `curl -N -H "Authorization: Bearer $TOKEN" localhost:8000/api/v1/stream/alerts` |
| **M3** | RAG + call script | R-019–R-020, R-051, R-054–R-055, R-060, R-097–R-100; Flow **7** | `make ingest` idempotent; insulin query hits label | `make ingest`; `pytest tests/ -k rag -q`; `curl -H "Authorization: Bearer $TOKEN" "localhost:8000/api/v1/search-docs?q=insulin+storage"` |
| **M4** | Tickets, check-in, n8n backend | R-021–R-024, R-045–R-046, R-052–R-058, R-081–R-083, R-088–R-090, R-091–R-093, R-096, **R-112, R-114**, R-141, R-144, R-146–R-147, R-151; **`strip_credentials.py` before any WF export**; Flow **1** (partial), Flows **2, 4, 5** | WF1 manual wait=1; reply parser **20+** tests; no-reply job; strip script tests green | `pytest tests/unit/test_ticket_state.py tests/unit/test_replies.py -q`; `pytest tests/ -k "checkin or outbox" -q`; `pytest n8n/scripts/test_strip_credentials.py -q` |
| **M5** | Ambulance + WF3 + WF-ERR + error webhook | R-025–R-027, R-059–R-062, R-078, R-084, R-094–R-095, R-148–R-149, **R-115**; Flow **3**, **10** (complete) | Book idempotent; driver **ARRIVED** in 10s; Sheets row updates; `POST /webhooks/n8n/error` → **202** + sync_logs | `pytest tests/ -k ambulance -q`; manual n8n WF3/WF-ERR |
| **M6** | MCP server | R-028–R-029, R-101–R-104, R-087; Flow **9** | Inspector lists **4** tools; `mcp_user` UPDATE fails | `cd mcp_server && npx @modelcontextprotocol/inspector uv run server.py`; `pytest tests/ -k mcp -q` |
| **M6b H-API** | Backend routes the web needs (no Next.js) | **R-038–R-041**, **R-047**, **R-050**, **R-063–R-077**; R-039 wallet rules; **R-113** | Each role sees **only its data**; wrong role **403**; [`/openapi.json`](http://localhost:8000/openapi.json) lists every route; copy written to [`docs/openapi.json`](docs/openapi.json) | `pytest tests/integration/test_rbac_shop_admin.py -q`; `pytest tests/integration/test_wallet_orders.py -q`; `curl -s localhost:8000/openapi.json \| jq '.paths \| keys \| length'`; `diff <(curl -s localhost:8000/openapi.json) docs/openapi.json` |
| **M7** | Next.js **UI only** (wires to existing API) | R-005–R-011, R-030–R-033, R-045–R-046, R-131–R-133, R-135–R-138, **R-139, R-142, R-143**; **not** R-042–R-044 (feed UI in M8) | Playwright happy path; Refresh never reloads; Vitest H2 | `cd web && pnpm test`; `pnpm exec playwright test`; `pnpm dev` |
| **M8** | Supabase Serendy (**order:** migrations → pgTAP → feed endpoint → feed page → importer) | R-034, R-042–R-044, R-105–R-109, R-150; Flow **8** | `supabase test db`; import pytest green; area isolation on `/feed` | `supabase db reset`; `supabase test db`; `pytest supabase/tests/test_import_feed.py -q`; `pytest tests/ -k feed -q` |
| **M9** | CI + replay + docs | R-127–R-130 | `make test` green; gitleaks clean | `make test`; `gitleaks detect --source .` |
| **M10** | Videos + README links | R-130; K3 **TBD** | README links incognito | Manual record per 9.4 |

**Vinay manual inside M4–M5:** n8n UI E5–E6, E9, F2–F3 (credentials, WF exports after strip script, tunnel).

---

## FILES PER MILESTONE

| Milestone | Path | Reason |
|-----------|------|--------|
| M1 | [`docker-compose.yml`](docker-compose.yml) | db pgvector, api service |
| M1 | [`.env.example`](.env.example), [`.gitignore`](.gitignore) (incl. `docs/_extracted_build_doc.txt`) | safe defaults; reading copy not shipped |
| M1 | [`Makefile`](Makefile) | `up`, `seed`, `ingest`, `test`, `demo-scenario` |
| M1 | [`scripts/startup.sh`](scripts/startup.sh), [`scripts/seed.py`](scripts/seed.py) | one-command demo boot |
| M1 | [`backend/`](backend/) skeleton, [`alembic/versions/0001_init.py`](backend/alembic/versions/0001_init.py), `0002_seed_roles.py` | schema + roles + **cost_rates** seed |
| M1 | [`backend/app/shared/`](backend/app/shared/) (models, queries, logging) | MCP + services reuse from day one |
| M1 | [`backend/app/api/v1/auth.py`](backend/app/api/v1/auth.py), [`backend/app/core/logging.py`](backend/app/core/logging.py) | login + **R-110** |
| M2 | [`backend/app/webhooks/orders.py`](backend/app/webhooks/orders.py) | HMAC orders |
| M2 | [`backend/app/api/v1/stream.py`](backend/app/api/v1/stream.py), [`backend/app/services/alerts.py`](backend/app/services/alerts.py) | SSE + NOTIFY **id only** |
| M2 | [`scripts/simulate_orders.py`](scripts/simulate_orders.py) | demo order flow |
| M3 | [`scripts/docs_corpus/`](scripts/docs_corpus/), [`backend/app/rag/`](backend/app/rag/) | ingest + search |
| M3 | [`backend/app/api/v1/orders.py`](backend/app/api/v1/orders.py) (call-script), [`tickets.py`](backend/app/api/v1/tickets.py) (symptoms) | RAG-facing medical routes |
| M4 | [`backend/app/domain/ticket_state.py`](backend/app/domain/ticket_state.py), [`replies.py`](backend/app/domain/replies.py) | state machine + parser |
| M4 | [`backend/app/services/outbox.py`](backend/app/services/outbox.py), [`backend/app/jobs/scheduler.py`](backend/app/jobs/scheduler.py) | outbox backoff + no-reply lock |
| M4 | [`backend/app/api/v1/calls.py`](backend/app/api/v1/calls.py) | **start** creates ticket; **complete** schedules check-in (DECIDED) |
| M4 | [`backend/app/webhooks/n8n.py`](backend/app/webhooks/n8n.py), [`backend/app/api/v1/checkins.py`](backend/app/api/v1/checkins.py) | n8n webhooks + by-code **[O1]** |
| M4 | [`n8n/scripts/strip_credentials.py`](n8n/scripts/strip_credentials.py) + tests | **before** any `n8n/workflows/*.json` export |
| M4 | [`n8n/workflows/WF1-checkin.json`](n8n/workflows/WF1-checkin.json), `WF2-reply-router.json` | exports (Vinay activates, after strip) |
| M5 | [`backend/app/api/v1/ambulance.py`](backend/app/api/v1/ambulance.py), [`backend/app/services/ambulance.py`](backend/app/services/ambulance.py), [`backend/app/domain/geo.py`](backend/app/domain/geo.py) | book + haversine assign |
| M5 | [`backend/app/api/v1/admin.py`](backend/app/api/v1/admin.py) (partial) | **reprocess [O6]** |
| M5 | [`backend/app/webhooks/n8n.py`](backend/app/webhooks/n8n.py) | **`POST /webhooks/n8n/error`** (with checkin-sent, reply) |
| M5 | `WF3-sheets-mirror.json`, `WF-ERR-error.json` | Sheets + errors |
| M5 | [`scripts/simulate_drivers.py`](scripts/simulate_drivers.py) | moving driver coordinates |
| M6 | [`mcp_server/server.py`](mcp_server/server.py), [`backend/alembic/versions/0004_mcp_user.py`](backend/alembic/versions/0004_mcp_user.py) | MCP + grants **[O5]** |
| M6b | [`backend/app/services/wallet.py`](backend/app/services/wallet.py), [`backend/app/api/v1/shop.py`](backend/app/api/v1/shop.py) | catalog, orders, wallet |
| M6b | [`backend/app/api/v1/deliveries.py`](backend/app/api/v1/deliveries.py), [`store.py`](backend/app/api/v1/store.py) | rider + store_operator |
| M6b | [`backend/app/api/v1/admin.py`](backend/app/api/v1/admin.py) (users, medicines, docs, sync-logs GET, **PUT roles**) | admin CRUD + **O3** |
| M6b | [`backend/app/api/v1/tickets.py`](backend/app/api/v1/tickets.py) (`summary` optional) | **R-047** |
| M6b | [`docs/openapi.json`](docs/openapi.json) | frozen OpenAPI snapshot |
| M7 | [`web/`](web/) Next.js mirroring [`docs/ui/UI Designs/`](docs/ui/UI%20Designs/) | UI wiring only **[O7]** |
| M7 | [`web/src/app/checkin/[code]/page.tsx`](web/src/app/checkin/[code]/page.tsx) | lookup by code + 3 buttons **[O2]** |
| M8 | [`supabase/migrations/`](supabase/migrations/) (roles **before** RLS) | Serendy schema |
| M8 | [`backend/app/api/v1/feed.py`](backend/app/api/v1/feed.py), [`supabase/import/import_feed.py`](supabase/import/import_feed.py) | feed read + importer |
| M8 | [`web/src/app/feed/page.tsx`](web/src/app/feed/page.tsx) | feed tab (after API) |
| M9 | [`.github/workflows/ci.yml`](.github/workflows/ci.yml), [`README.md`](README.md) per **9.6** | CI + docs |

---

## OPEN QUESTIONS

| Topic | Issue | Recommended answer |
|-------|--------|---------------------|
| **`n8n/scripts/strip_credentials.py`** | Listed in 4.11 / J2 | **Build in M4** (test-first) **before** any workflow JSON is exported. |
| **K3 video URLs** | Doc: “URLs TBD until recorded” | Keep literal **TBD** in README until Vinay pastes links after recording. |
| **J3 monorepo README** | Application kit cross-links | **README per Section 9.6** (one-liner, what I built, architecture, quick start, env table, demo links, tests, security). |
| **Check-in UI 3 vs 4 buttons** | Stitch prompt 8.1 shows four buttons | **Follow O2** (3 buttons on web); WF1 message still lists **“4 = Other help”** for channels. |
| **Section 10.7 G2 vs 4.5** | G2 says INSERT only on `outbox` | **Follow O5** (INSERT on tickets, ticket_events, task_costs, outbox). |
| **`wallet_transactions.type`** | Section 5.2 `seed_credit/order_debit` vs Phase B prompt `debit/credit` | Use **doc 5.2** enum values in migrations + seed. |
| **`profiles` FK `auth.users`** | 5.5 shows Supabase Auth FK | **Doc 4.7**: `profiles.id` = backend `users.id`; no Supabase Auth login for demo. |
| **Optional main-Postgres RLS** | 4.7 optional tickets RLS | **Skip for demo** unless time; rely on FastAPI `require_roles` + tests for 403s. |
| **`docs/_extracted_build_doc.txt`** | PDF text extract for planning | **Keep locally** as reading copy; **`.gitignore`**; never a deliverable. |
| **Replay-window timestamp** | Section 9.2 mentions rejecting requests **>5 minutes** but order webhook has **no timestamp header** in 4.2.1 | **Do not implement** until Vinay confirms header name and clock skew rules. |
| **Supabase roles migration order** | RLS policies need roles to exist | **`...00007_roles_serendy_...sql` before `...00003_rls_policies.sql`** (renumber if needed so roles run first). |
| **passlib/python-jose vs pwdlib/PyJWT** | Phase B text mixes libraries | **PyJWT + pwdlib[bcrypt]** everywhere (match pyproject in 4.11). |
| **30-day message retention** | ASSUMPTION nightly delete | **Document in README only** for demo; no implementation required unless Vinay asks. |
| **WF1 option text** | Channel vs web check-in | WF1 Gmail/WhatsApp/Telegram body keeps **four options including “4 = Other help”**; web stays three buttons (O2). |

---

## DECIDED (not open questions)

| Topic | Decision |
|-------|----------|
| **Symptoms before ticket exists** | `POST /api/v1/calls/{call_id}/start` creates the **ticket** (status **OPEN**, linked to call + order; **idempotent** — second start returns same ticket) and returns **`ticket_id`**. Symptoms during the call use existing `POST /api/v1/tickets/{ticket_id}/symptoms` and `/symptoms/stream`. `POST /api/v1/calls/{call_id}/complete` uses that ticket, accepts **`symptom_ids`**, creates the **check-in** and **outbox** row; it **does not** create the ticket. **No new endpoints.** |
| **Web check-in messages** | Add **`web`** to `messages.channel` CHECK (doc 5.3); web replies write a `messages` row like other channels. |

---

## MANUAL STEPS FOR VINAY

| Step | Blocks |
|------|--------|
| **Phase A** installs: Git, Docker Desktop, Python 3.12 + **uv**, Node 22 LTS + **pnpm**, Cursor; verify `docker compose version`, `uv --version`, `pnpm --version` | M1 |
| Add [`.cursor/rules/no-git.mdc`](.cursor/rules/no-git.mdc), [`.gitleaks.toml`](.gitleaks.toml), **pre-push** hook running `gitleaks detect --source .` | M1+ |
| Create empty GitHub repo; never commit `.env` | M1+ |
| Meta WhatsApp System User token + phone number ID in n8n (optional; `WHATSAPP_ENABLED=true`) | M4 E5–E6 (WF1 send) |
| Telegram bot token; user presses Start | M4 WF1/WF2 |
| Gmail + Google Sheets OAuth in n8n | M4 WF1, M5 WF3 |
| **cloudflared** tunnel → n8n; set `WEBHOOK_URL` | M4 E4 (WhatsApp/Telegram callbacks) |
| Register Meta webhook once to WF2 production URL | M4 E9 |
| Export n8n workflows **after** `strip_credentials.py` passes | M4 |
| Supabase cloud project; `supabase link`; set `serendy_app` / `serendy_importer` passwords in `.env` | M8 |
| Generate [`supabase/ai-generated/schema_from_ai.sql`](supabase/ai-generated/schema_from_ai.sql) in a **separate fresh Cursor chat** (no @-files), unedited, **before** writing [`supabase/REVIEW.md`](supabase/REVIEW.md) | M8 I4 |
| `supabase db push` to cloud when ready (optional for laptop-only demo) | M8 |
| `ollama pull nomic-embed-text` (or via startup.sh) | M3 |
| Claude Desktop `claude_desktop_config.json` for MCP (local only, gitignored) | M6 G3 |
| **K1 / K2** demo recordings (Autostep + DPDA Looms per 9.4) | M10 |
| **J4**: review diff, `gitleaks`, `make test`, commit, push, make repo public after secret check | M9+ |
| **Lighthouse** 90+ check on web (manual, per 10.8) | M7 |
| Record Serendy video 9.4.3; paste **TBD** URLs when ready (K3) | M10 |

---

## EXPECTED LOG LINES PER FLOW

Read each table **top to bottom** (order matters). **Milestone** = first build that must emit the line. Debug: grep `request_id` or `ticket=T-17` per Section 2.7.4.

### Flow 1: life-saving order → alert → call → check-in → reply

| # | Level | Event code | Example message | Milestone |
|---|-------|------------|-----------------|-----------|
| 1 | INFO | ORDER_PLACED | Order BLK-240117 placed by customer aarav@no-email.invalid, ₹899 taken from wallet (balance ₹101) | M2 / M6b |
| 2 | INFO | LIFE_SAVING_DETECTED | Order BLK-240117 contains a life-saving medicine (Insulin glargine pen) | M2 |
| 3 | INFO | ALERT_SENT | Medical support alerted live about order BLK-240117 (dashboard event 1042) | M2 |
| 4 | INFO | ORDER_DELIVERED | Order BLK-240117 delivered by rider_12; call task created | M2 |
| 5 | INFO | CALL_STARTED | Agent support@demo started the call for BLK-240117; ticket T-17 opened | M4 *(ticket opens on **call start**, DECIDED)* |
| 6 | INFO | CALL_COMPLETED | Agent support@demo finished the call for BLK-240117 (outcome reached_ok); check-in scheduled | M4 |
| 7 | INFO | CHECKIN_TIMER_STARTED | 30-minute check-in timer started in n8n for ticket T-17 (code MA-7F3K) | M4 |
| 8 | INFO | CHECKIN_SENT | Check-in sent on WhatsApp (attempt 1 of 3) | M4 |
| 9 | INFO | CHECKIN_SENT | Check-in sent on Telegram (attempt 1 of 3) | M4 |
| 10 | INFO | CHECKIN_SENT | Check-in sent on Gmail (attempt 1 of 3) | M4 |
| 10a | INFO | TASK_COST_RECORDED | Recorded whatsapp_message cost ₹0.50 for ticket TKT-000017 (1 unit) | M6 **R-029** |
| 10b | INFO | TASK_COST_RECORDED | Recorded n8n_execution cost ₹0.01 for ticket TKT-000017 (1 unit) | M6 **R-029** |
| 11 | INFO | TICKET_STATUS_CHANGED | Ticket T-17 moved OPEN → CHECKIN_SENT | M4 |
| 11a | INFO | CHECKIN_CODE_LOOKUP | Customer looked up check-in code MA-7F3K | **O1** M4 |
| 11b | WARN | CHECKIN_CODE_NOT_FOUND | Check-in code MA-XXXX not found for this customer | **O1** M4 |
| 12 | INFO | REPLY_RECEIVED | Reply "1" received on WhatsApp for code MA-7F3K (choice ALL_GOOD) | M4 |
| 13 | INFO | TICKET_CLOSED | Ticket T-17 closed: customer said all good | M4 |

### Flow 2: reply 2 (talk) or 4 (other help)

| # | Level | Event code | Example message | Milestone |
|---|-------|------------|-----------------|-----------|
| 1 | INFO | REPLY_RECEIVED | Reply "2" received on Telegram for code MA-7F3K (choice TALK) | M4 |
| 2 | INFO | TICKET_STATUS_CHANGED | Ticket T-17 moved CHECKIN_SENT → NEEDS_CALLBACK; put at the top of the agent queue | M4 |

### Flow 3: reply 3 → verify → driver → arrived

| # | Level | Event code | Example message | Milestone |
|---|-------|------------|-----------------|-----------|
| 1 | INFO | REPLY_RECEIVED | Reply "3" received on WhatsApp for code MA-7F3K (choice AMBULANCE) | M4 |
| 2 | INFO | TICKET_ESCALATED | Ticket T-17 escalated; waiting for an agent to verify (nothing booked yet) | M4 |
| 3 | INFO | AMBULANCE_VERIFIED | Agent support@demo verified the need and booked an ambulance for ticket T-17 | M5 |
| 4 | INFO | DRIVER_AUTO_ASSIGNED | Nearest free driver driver2@demo assigned (2.4 km away) to ambulance request AR-5 | M5 |
| 5 | INFO | AMBULANCE_EN_ROUTE | Driver driver2@demo pressed Start session; arrival simulated in 10 s | M5 |
| 6 | INFO | AMBULANCE_ARRIVED | Ambulance request AR-5 marked arrived (simulated) | M5 |
| 7 | INFO | AMBULANCE_HANDED_OVER | Driver driver2@demo marked request AR-5 handed over; ticket T-17 AMBULANCE_COMPLETED | M5 |

### Flow 4: no reply → timeout

| # | Level | Event code | Example message | Milestone |
|---|-------|------------|-----------------|-----------|
| 1 | INFO | NO_REPLY_CHECK | Scheduler checked 3 check-ins waiting for a reply | M4 |
| 2 | WARN | NO_REPLY_TIMEOUT | No reply for ticket T-17 after 60 minutes | M4 |
| 3 | INFO | TICKET_STATUS_CHANGED | Ticket T-17 moved CHECKIN_SENT → NEEDS_CALLBACK (decided by the backend scheduler) | M4 |

### Flow 5: channel send failure and retry

| # | Level | Event code | Example message | Milestone |
|---|-------|------------|-----------------|-----------|
| 1 | WARN | CHECKIN_SEND_RETRY | WhatsApp send failed, retrying (attempt 1 of 3): reason="token rejected" status=401 | M4 |
| 2 | WARN | CHECKIN_SEND_RETRY | WhatsApp send failed, retrying (attempt 2 of 3): reason="token rejected" status=401 | M4 |
| 3 | INFO | CHECKIN_SENT | Check-in sent on Telegram (attempt 1 of 3) (the other channels are not delayed) | M4 |
| 4 | ERROR | CHECKIN_SEND_FAILED | WhatsApp send failed after 3 attempts: reason="token rejected" status=401 | M4 |
| 5 | ERROR | N8N_WORKFLOW_FAILED | WF1 Check-in failed at node Send WhatsApp (channel whatsapp); WF-ERR started | M4 / M5 |

### Flow 6: login and refresh token

| # | Level | Event code | Example message | Milestone |
|---|-------|------------|-----------------|-----------|
| 1 | INFO | LOGIN_OK | User support@demo logged in (roles medical_support) | M1 |
| 2 | WARN | LOGIN_FAILED | Login failed for support@demo: reason="wrong password" status=401 (the password is never logged) | M1 |
| 3 | INFO | TOKEN_REFRESHED | Access token refreshed for support@demo (valid 15 min) | M1 / M7 |
| 4 | WARN | TOKEN_REFRESH_REJECTED | Refresh token expired for support@demo: status=401; user must log in again | M1 / M7 |
| 5 | INFO | ROLES_UPDATED | Admin admin@demo updated roles for user agent2@demo | **O3** M6b |

### Flow 7: symptom search stream

| # | Level | Event code | Example message | Milestone |
|---|-------|------------|-----------------|-----------|
| 1 | INFO | SYMPTOM_LOGGED | Symptom logged on ticket T-17 (severity moderate) | M3 |
| 2 | INFO | SYMPTOM_STREAM_STARTED | Streaming library matches for ticket T-17 | M3 |
| 3 | INFO | SYMPTOM_STREAM_DONE | Sent 3 matching snippets with citations in 0.8 s | M3 |
| 4 | ERROR | EMBEDDINGS_UNAVAILABLE | Library search failed after 3 attempts: reason="Ollama not reachable" status=503 | M3 |

### Flow 8: Serendy feed import

| # | Level | Event code | Example message | Milestone |
|---|-------|------------|-----------------|-----------|
| 1 | INFO | FEED_IMPORT_STARTED | Feed import started from sample_feed.json as serendy_importer | M8 |
| 2 | WARN | FEED_ROW_REJECTED | Row 14 rejected: reason="price is negative" | M8 |
| 3 | INFO | FEED_IMPORT_DONE | Feed import finished: 40 inserted, 0 updated, 2 rejected, 0 skipped | M8 |
| 4 | INFO | FEED_IMPORT_DONE | Second run: 0 inserted, 0 updated, 42 skipped (nothing changed) | M8 |

### Flow 9: MCP tool call

| # | Level | Event code | Example message | Milestone |
|---|-------|------------|-----------------|-----------|
| 1 | INFO | MCP_TOOL_CALLED | Claude Desktop called list_tasks (date today, status OPEN) | M6 |
| 2 | INFO | MCP_TOOL_DONE | list_tasks returned 4 tasks in 120 ms | M6 |
| 3 | WARN | MCP_TOOL_REJECTED | create_automation_ticket rejected: reason="unknown order BLK-999999" status=404 | M6 |

### Flow 10: rejected input and n8n error workflow

| # | Level | Event code | Example message | Milestone |
|---|-------|------------|-----------------|-----------|
| 1a | WARN | WEBHOOK_REJECTED | Internal call rejected: reason="missing or wrong X-Internal-Token" status=401 | **O4** M4 |
| 1 | WARN | WEBHOOK_REJECTED | Order event rejected: reason="delivered arrived before placed for BLK-240118" status=409 | M2 |
| 2 | WARN | WEBHOOK_DUPLICATE | Order event evt_01JF0Z8Y5K2R already processed; ignored | M2 |
| 3 | ERROR | N8N_WORKFLOW_FAILED | WF3 Sheets mirror failed at node Update Row: reason="Google Sheets quota" status=429 | M5 |
| 4 | INFO | N8N_ALERT_SENT | WF-ERR sent the failure alert on Telegram and Gmail | M5 |
| 5 | INFO | SYNC_LOG_WRITTEN | Failure saved to Sync logs (execution 1043) | M5 |
| 6 | INFO | WEBHOOK_REPROCESSED | Admin reprocessed failed webhook event evt_… successfully | **O6** M5 |
| 7 | ERROR | WEBHOOK_REPROCESS_FAILED | Admin reprocess failed for webhook event evt_… | **O6** M5 |

---

## PROGRESS

| milestone | status | evidence |
|-----------|--------|----------|
| M1 | done | `test_auth.py`/`test_logging.py`; `curl /healthz`; `alembic downgrade base && upgrade head`; `startup.sh`×2 users=20 wallets=1000000 |
| M2 | done | `test_webhook_duplicate_event` (202×2, 1 order/alert); `test_webhook_bad_signature` (401); `test_sse_stream_alert_within_two_seconds` (`measured_sse_latency_seconds=…`); `pytest -k webhook` |
| M3 | done | `make ingest`×2 idempotent; `pytest tests/ -k rag -q` → 6 passed; Flow 7 caplog (`SYMPTOM_*`, `EMBEDDINGS_UNAVAILABLE`) |
| M4 | in progress | `pytest tests/unit/test_ticket_state.py tests/unit/test_replies.py -q` (39); calls/start+complete, n8n webhooks, outbox, scheduler wired; WF exports manual |
| M5 | not started | |
| M6 | not started | |
| M6b H-API | not started | |
| M7 | not started | |
| M8 | not started | |
| M9 | not started | |
| M10 | not started | |
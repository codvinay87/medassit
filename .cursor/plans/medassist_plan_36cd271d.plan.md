---
name: MedAssist PLAN
overview: "Single deliverable after you confirm: [PLAN.md](/Users/vinaysinghania/Downloads/MedAssist/PLAN.md) at the monorepo root — a beginner-readable build plan for MedAssist (backend-first, then Next.js web), aligned with `docs/Copy of Freelance Application Kits – Dec 2026.pdf` and overrides O1–O8. Mobile is out of scope."
todos:
  - id: confirm-plan
    content: User confirms plan → write full PLAN.md at repo root (expand 2.7.3 log tables inline if desired)
    status: pending
  - id: m1-backend
    content: "M1: docker-compose, Alembic 0001/0002, seed, startup.sh, auth, logging"
    status: pending
  - id: m2-alerts
    content: "M2: order webhook HMAC, SSE, simulate_orders"
    status: pending
  - id: m7-web
    content: "M7: Next.js from docs/ui with auth/SSE/check-in O1-O2"
    status: pending
isProject: false
---

# MedAssist build plan (PLAN.md)

**Repo root:** `/Users/vinaysinghania/Downloads/MedAssist` (greenfield today: only [`docs/`](docs/) with master PDF and [`docs/ui/`](docs/ui/)).

**Master doc:** [`docs/Copy of Freelance Application Kits – Dec 2026.pdf`](docs/Copy%20of%20Freelance%20Application%20Kits%20%E2%80%93%20Dec%202026.pdf) (Tab 1 = Sections 0–9; Tab 2 = Section 10). UI reference: [`docs/ui/UI Designs/`](docs/ui/UI%20Designs/) (`login`, `shop`, `orders`, `check_in`, `area_feed`, `8.2_live_alerts` … `8.9_store_operator`, plus [`medquick_clinical_design_system.md`](docs/ui/UI%20Designs/medquick_clinical_design_system.md)).

Upon your confirmation, this content is written verbatim (with any edits you request) to **`PLAN.md`** at the repo root. No other code files in this planning step.

---

## WHAT WE'RE BUILDING

MedAssist is a **Blinkit-style medical support demo**: a customer places a medicine order on a small web shop; if the order includes a **life-saving** SKU, medical support gets a **live alert**; after delivery the agent runs a **cited call script** (RAG over public labels); finishing the call opens a **ticket** and schedules a **30-minute check-in** sent in parallel on WhatsApp, Telegram, and Gmail via **n8n**; the customer replies **1 / 2 / 3** (or free text on channels for “other”); reply **3** escalates until an agent **verifies and books** an ambulance; the **nearest free driver** is auto-assigned and simulates arrival in 10 seconds; every status change mirrors to **Google Sheets**; an **MCP server** lets Claude Desktop list tasks, costs, open tickets, and search docs; a **Serendy-style area feed** lives in **Supabase** and is read only through the backend with RLS. Everything is fake data, laptop Docker Compose, demo disclaimers everywhere.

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
  Agent->>API: POST calls/complete → ticket OPEN, check-in SCHEDULED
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
3. **Agent** opens call screen: general steps + **RAG pointers**; logs symptom → streamed **snippets only**; completes call → ticket **OPEN**, check-in **MA-7F3K**, `CHECKIN_TIMER_STARTED` in n8n.
4. After wait, **check-in** arrives on three channels → `CHECKIN_SENT`, ticket **CHECKIN_SENT**.
5. Customer replies **3** on WhatsApp → `REPLY_RECEIVED`, `TICKET_ESCALATED`; agent verifies and **Book ambulance** → `AMBULANCE_VERIFIED`, `DRIVER_AUTO_ASSIGNED`.
6. Driver **Start session** → `AMBULANCE_EN_ROUTE`, then simulated `AMBULANCE_ARRIVED`, `AMBULANCE_HANDED_OVER`, ticket completes.

(Alternate demos: reply **1** closes ticket; **no reply 60m** → `NEEDS_CALLBACK`; broken WhatsApp credential → retries then `WF-ERR` + Sync logs.)

---

## REQUIREMENTS CHECKLIST

Format: **R-###** — testable statement — tag `[section]` or `[O#]`.

### Cross-cutting (explicit)

- **R-001** — Cursor/agent runs **no git** commands (branch, commit, push, stash); Vinay owns all git. `[0]`, `[9.7]`
- **R-002** — Secrets exist **only** in `.env` (git-ignored) and n8n credential store; never in code, commits, or logs. `[4.10]`, `[9.2]`
- **R-003** — [`.env.example`](.env.example) is **add-only**: every var has `# <what>. Empty: <effect>. Expects: <values>` with `<PLACEHOLDER>` values. `[4.10]`, `[10.0]`
- **R-004** — Seed/demo data uses **fake** people only (`example.com`, `+9198000000xx`, `@no-email.invalid`); Vinay’s real phone only in `DEMO_CUSTOMER_PHONE` env. `[7 B4]`, `[9.3]`
- **R-005** — Access + refresh tokens live **in memory** on web; sent as `Authorization: Bearer`; on **401**, refresh **once** via `POST /api/v1/auth/refresh` then retry; else `/login`; **no cookies**. `[4.1]`, `[10.8 H2]`
- **R-006** — Client-side **route guard** per role; no Next.js middleware for roles; rider cannot open `/alerts`. `[10.8 H2]`
- **R-007** — **Refresh** control never reloads page; shows `Updated <time> IST`; all displayed times **IST**. `[8 shared]`, `[10.8 H2]`
- **R-008** — Money stored as **integer paise**; UI shows **₹**; wallet updates use `SELECT ... FOR UPDATE`. `[5.2]`, `[10.8 H5]`
- **R-009** — `Idempotency-Key` on `POST /api/v1/orders` and ambulance booking; double-click harmless. `[4.8]`, `[10.8 H3]`
- **R-010** — SSE/fetch streams deliver **snippets/events only**; reconnect with **backoff**; `Last-Event-ID` replay 10 minutes. `[4.4]`, `[10.8 H3]`
- **R-011** — Every screen: **loading**, **empty**, **error** states; errors plain English + `request_id`. `[4.9]`, `[2.1.2]`
- **R-012** — Logs: IST timestamp, level, **UPPER_SNAKE** code, plain message, `request_id`; never passwords, tokens, OTPs, full phones, message bodies. `[2.7]`, `[9.3]`
- **R-013** — Implement **only** endpoints listed in this checklist (plus doc health/internal/webhooks); no invented routes. `[4.1]`
- **R-014** — Run **format** only on touched files; where doc says tests-first, write tests before implementation. `[10.0]`
- **R-015** — [`scripts/startup.sh`](scripts/startup.sh) safe to run **twice** (same row counts and wallet balances). `[7 B4]`, `[9.4]`

### Functional requirements (FR)

- **R-016** — `POST /webhooks/orders` accepts `order.placed|delivered|cancelled`, HMAC raw body, idempotent `event_id`. `[FR-01]`, `[4.2.1]`
- **R-017** — Life-saving order creates alert; SSE to medical support **within 2s**. `[FR-02]`, `[FR-03]`
- **R-018** — Delivered → alert **CALL_NOW** + `calls` PENDING. `[FR-04]`
- **R-019** — Call script: general steps + ≥3 cited pointers per life-saving medicine. `[FR-05]`, `[4.1.2]`
- **R-020** — Symptom log + `/symptoms/stream`: snippets + citations only, no LLM advice. `[FR-06]`
- **R-021** — Call complete opens ticket, schedules check-in (except `not_reachable` → NEEDS_CALLBACK, no check-in). `[FR-07]`, `[4.1.1]`
- **R-022** — n8n WF1: wait, re-check internal, parallel tri-channel send, report `checkin-sent`. `[FR-08]`, `[4.3.1]`
- **R-023** — WF2 routes inbound to `POST /webhooks/n8n/reply`; match code or single open check-in per sender. `[FR-09]`, `[4.2.4]`
- **R-024** — Parser: 1→ALL_GOOD close; 3→ESCALATED (no auto-book); 2 or OTHER(4)→NEEDS_CALLBACK; 60m no reply→NEEDS_CALLBACK. `[FR-10]`, `[4.6]`
- **R-025** — Agent Book ambulance after verify; auto nearest driver; driver en_route; ARRIVED after `AMBULANCE_ARRIVAL_SIM_SECONDS`. `[FR-11]`
- **R-026** — Ticket status changes → outbox → WF3 Sheets upsert one row per ticket. `[FR-12]`
- **R-027** — n8n failure → WF-ERR → Telegram+Gmail alert + `sync_logs` (+ backend error webhook). `[FR-13]`
- **R-028** — MCP four tools with Section 4.5 schemas; stderr logging only. `[FR-14]`, `[4.5]`
- **R-029** — `task_costs` rows for outbound messages, embeddings, n8n executions. `[FR-15]`
- **R-030** — Six roles; server enforces on every route. `[FR-16]`
- **R-031** — Admin: users/roles, medicines, docs upload/reindex, sync logs (+ reprocess per O6). `[FR-17]`
- **R-032** — Rider deliveries + idempotent delivered. `[FR-18]`
- **R-033** — Store operator orders + packed/handed_to_rider. `[FR-19]`
- **R-034** — Serendy feed area-scoped, RLS, import idempotent, REVIEW.md. `[FR-20]`, `[5.5]`

### REST API (each endpoint)

**Auth / me**

- **R-035** — `POST /api/v1/auth/login` — roles: anyone — returns access JWT (15m) + refresh; bcrypt; errors `LOGIN_FAILED` 401 — not idempotent. `[4.1]`
- **R-036** — `POST /api/v1/auth/refresh` — anyone — new access JWT; `TOKEN_REFRESH_REJECTED` 401 — not idempotent. `[4.1]`
- **R-037** — `GET /api/v1/me` — any authenticated — user + roles — 401 if missing token. `[4.1]`

**Customer shop / wallet / feed**

- **R-038** — `GET /api/v1/catalog` — customer — medicine list + prices — 403 wrong role. `[4.1]`
- **R-039** — `POST /api/v1/orders` — customer — **Idempotency-Key** required — wallet debit + order in one TX — 402 `INSUFFICIENT_BALANCE` — duplicate key same result. `[4.1]`, `[4.8]`
- **R-040** — `GET /api/v1/me/wallet` — customer — balance + transactions. `[4.1]`
- **R-041** — `GET /api/v1/me/orders` — customer — own orders. `[4.1]`
- **R-042** — `GET /api/v1/feed?tab=trending|new|saved` — customer — via `SUPABASE_DB_URL` + claims — 403 wrong role. `[4.1]`, `[4.7]`
- **R-043** — `POST /api/v1/feed/items/{id}/save` — customer — idempotent save. `[4.1]`
- **R-044** — `DELETE /api/v1/feed/items/{id}/save` — customer — unsave. `[4.1]`
- **R-045** — `GET /api/v1/checkins/by-code/{code}` — **customer only, own check-in only** — returns `{id, status, ticket_id, expires_at}` — else **404**; logs `CHECKIN_CODE_LOOKUP` / `CHECKIN_CODE_NOT_FOUND` (WARN). `[O1]`
- **R-046** — `POST /api/v1/checkins/{id}/reply` — customer owns check-in — body choice 1|2|3 — same parser/service as n8n — idempotent via message semantics. `[4.1]`, `[O2]`, `[10.8 H5]`

**Medical support / shared**

- **R-047** — `POST /api/v1/tickets/{id}/summary` — medical_support, admin — optional stretch — Ollama `SUMMARY_MODEL`, citations only — 403 others — 503 if no snippets. `[4.1]`, `[10.8b]`
- **R-048** — `GET /api/v1/alerts?status=NEW,CALL_NOW` — medical_support, admin. `[4.1]`
- **R-049** — `GET /api/v1/stream/alerts` — medical_support, admin — SSE — `X-Accel-Buffering: no` — keepalive 15s. `[4.4]`
- **R-050** — `GET /api/v1/orders/{order_id}` — medical_support, admin, store_operator (own store). `[4.1]`
- **R-051** — `GET /api/v1/orders/{order_id}/call-script` — medical_support. `[4.1.2]`
- **R-052** — `POST /api/v1/calls/{call_id}/start` — medical_support — IN_PROGRESS. `[4.1]`
- **R-053** — `POST /api/v1/calls/{call_id}/complete` — medical_support — opens ticket/check-in or NEEDS_CALLBACK — 409 `CALL_ALREADY_COMPLETED`. `[4.1.1]`
- **R-054** — `POST /api/v1/tickets/{ticket_id}/symptoms` — medical_support — JSON log. `[4.1]`
- **R-055** — `POST /api/v1/tickets/{ticket_id}/symptoms/stream` — medical_support — SSE snippets only. `[4.1.3]`
- **R-056** — `GET /api/v1/tickets` — medical_support, admin — filters status, assigned_to, date. `[4.1]`
- **R-057** — `GET /api/v1/tickets/{ticket_id}` — medical_support, admin — timeline, messages, costs. `[4.1]`
- **R-058** — `POST /api/v1/tickets/{ticket_id}/transition` — medical_support, admin — state machine — 409 invalid. `[4.6]`
- **R-059** — `POST /api/v1/tickets/{ticket_id}/ambulance-requests` — medical_support — **Idempotency-Key** — auto-assign driver — 409 if no driver (ticket stays ESCALATED). `[4.1]`, `[10.6 F1]`
- **R-060** — `GET /api/v1/search-docs` — medical_support, admin — same as MCP search. `[4.1]`

**Ambulance driver**

- **R-061** — `GET /api/v1/ambulance-requests?mine=true` — ambulance_driver. `[4.1]`
- **R-062** — `POST /api/v1/ambulance-requests/{id}/status` — assigned driver — `en_route` starts timer; `handed_over`, `cancelled`; not `arrived` (backend timer). `[4.1]`

**Rider / store**

- **R-063** — `GET /api/v1/deliveries?mine=true` — rider. `[4.1]`
- **R-064** — `POST /api/v1/deliveries/{id}/status` — rider — `picked_up|delivered` — delivered emits internal `order.delivered` once. `[4.1]`
- **R-065** — `GET /api/v1/store/orders` — store_operator. `[4.1]`
- **R-066** — `POST /api/v1/store/orders/{id}/status` — store_operator — `packed|handed_to_rider`. `[4.1]`

**Admin**

- **R-067** — `GET /api/v1/admin/users` — admin. `[4.1]`
- **R-068** — `POST /api/v1/admin/users` — admin — create demo user. `[4.1]`
- **R-069** — `PATCH /api/v1/admin/users/{id}` — admin — update profile fields. `[4.1]`
- **R-070** — `PUT /api/v1/admin/users/{id}/roles` — admin — **full role list replace** — removing own admin → **409** — log `ROLES_UPDATED` (INFO) with admin id, target id, old+new roles; no audit table. `[O3]` (replaces doc PATCH roles)
- **R-071** — `GET /api/v1/admin/medicines` — admin. `[4.1]`
- **R-072** — `POST /api/v1/admin/medicines` — admin. `[4.1]`
- **R-073** — `PATCH /api/v1/admin/medicines/{id}` — admin — life-saving flag. `[4.1]`
- **R-074** — `GET /api/v1/admin/docs` — admin. `[4.1]`
- **R-075** — `POST /api/v1/admin/docs` — admin — multipart upload. `[4.1]`
- **R-076** — `POST /api/v1/admin/docs/{id}/reindex` — admin. `[4.1]`
- **R-077** — `GET /api/v1/admin/sync-logs` — admin — n8n + import failures. `[4.1]`
- **R-078** — `POST /api/v1/admin/sync-logs/{id}/reprocess` — admin — **only** `webhook_events` row status **FAILED** — re-run same processor — second call **409 `ALREADY_PROCESSED`** — logs `WEBHOOK_REPROCESSED`, `WEBHOOK_REPROCESS_FAILED` (ERROR). `[O6]`

**Health / webhooks / internal**

- **R-079** — `GET /healthz` — anyone — `{"status":"ok","db":"ok"}`. `[4.1]`
- **R-080** — `POST /webhooks/orders` — simulator — HMAC `ORDER_WEBHOOK_SECRET` — 401 bad sig — 202 duplicate — 409 `ORDER_NOT_PLACED` if delivered before placed — reject events older than 5 minutes. `[4.2.1]`, `[9.2]`
- **R-081** — `GET /internal/checkins/{checkin_id}` — n8n — **`X-Internal-Token`** `hmac.compare_digest` — else 401 `WEBHOOK_REJECTED`. `[4.1]`, `[O4]`
- **R-082** — `POST /webhooks/n8n/checkin-sent` — n8n — internal token — idempotent on `provider_message_id`. `[4.2.3]`, `[O4]`
- **R-083** — `POST /webhooks/n8n/reply` — n8n — internal token — parser tests ≥20 cases. `[4.2.4]`, `[O4]`
- **R-084** — `POST /webhooks/n8n/error` — n8n WF-ERR — internal token — persists `sync_logs`. `[4.2.6]`, `[O4]`

### Data model and migrations (main Postgres)

- **R-085** — Alembic `0001_init`: extensions `pgcrypto`, `citext`, `vector`; tables **5.1–5.4** incl. wallets, `wallet_transactions`, `driver_locations`, `dashboard_events`, `webhook_events`, `outbox`, `sync_logs`, HNSW on `doc_chunks.embedding vector(768)`. `[5]`, `[7 B3]`
- **R-086** — `0002_seed_roles`: six role codes seeded. `[5.1]`
- **R-087** — `0005_mcp_user` (or next): role `mcp_user` grants per **O5** (not Section 10.7 G2 text). `[O5]`
- **R-088** — Ticket status changes only via `transition()` in [`app/domain/ticket_state.py`](backend/app/domain/ticket_state.py). `[4.6]`
- **R-089** — Partial unique `uq_tickets_open_per_order_type`; check-in codes `MA-XXXX` charset. `[5.3]`
- **R-090** — `webhook_events.event_id` unique; processing failed still 202. `[4.9]`

### n8n workflows

- **R-091** — WF1 node names match Section 4.3.1; Error Workflow = WF-ERR; retries 3; Header Auth. `[4.3]`
- **R-092** — WF1 Code node strips medicine names/area/notes before external send. `[4.2.2]`
- **R-093** — WF2 reply router → backend reply webhook. `[4.3.2]`
- **R-094** — WF3 Sheets mirror upsert not append-only duplicates. `[4.3.3]`
- **R-095** — WF-ERR alerts + posts error payload to backend. `[4.3.4]`
- **R-096** — Exports in [`n8n/workflows/*.json`](n8n/workflows/) with credentials stripped for git. `[4.11]`, `[9.4.2]`

### RAG (Ollama)

- **R-097** — Corpus ≥10 markdown files with front matter `title, url, licence, medicine_sku`. `[7 D1]`
- **R-098** — Ingest: chunk ~800 tokens, embed `nomic-embed-text` 768d; second ingest 0 new embeddings. `[7 D2]`
- **R-099** — Search cosine `<=>`, score floor 0.75, medicine filter optional. `[7 D3]`
- **R-100** — `EMBEDDINGS_UNAVAILABLE` after 3 retries (tenacity). `[4.9]`

### MCP server

- **R-101** — FastMCP stdio; tools: `list_tasks`, `get_task_cost`, `create_automation_ticket`, `search_docs`. `[4.5]`
- **R-102** — `mcp_user`: **SELECT** on read tables; **INSERT** on `tickets`, `ticket_events`, `task_costs`, `outbox`; **no UPDATE/DELETE** — pytest proves UPDATE/DELETE fail. `[O5]`
- **R-103** — `create_automation_ticket` uses shared service + default idempotency `mcp:{order_no}:{type}:{date}`. `[4.5]`
- **R-104** — Connect via `MCP_DATABASE_URL` only. `[4.10]`

### Serendy (Supabase)

- **R-105** — Six migrations + roles `serendy_app` / `serendy_importer` per [`supabase/migrations/`](supabase/migrations/). `[4.11]`, `[5.5]`
- **R-106** — pgTAP [`supabase/tests/rls.test.sql`](supabase/tests/rls.test.sql) policies per 4.7. `[10.9 I2]`
- **R-107** — `import_feed.py` idempotent `(partner_id, partner_sku)` + `content_hash`. `[10.9 I3]`
- **R-108** — Backend feed sets `request.jwt.claims` + `app.user_id` per transaction. `[4.7]`
- **R-109** — `REVIEW.md` critiques `ai-generated/schema_from_ai.sql` unedited. `[9.5]`

### Logging `[2.7]` (+ overrides)

- **R-110** — Logger supports `LOG_FORMAT=text|json`, `LOG_LEVEL`; every line includes `request_id` from `X-Request-ID`. `[2.7.1]`
- **R-111** — Flow 1–10 event codes emitted as in Section 2.7.3 tables (ORDER_PLACED … SYNC_LOG_WRITTEN). `[2.7.3]`
- **R-112** — O1 codes: `CHECKIN_CODE_LOOKUP`, `CHECKIN_CODE_NOT_FOUND`. `[O1]`
- **R-113** — O3: `ROLES_UPDATED`. `[O3]`
- **R-114** — O4: `WEBHOOK_REJECTED` on bad internal token (401). `[O4]`
- **R-115** — O6: `WEBHOOK_REPROCESSED`, `WEBHOOK_REPROCESS_FAILED`. `[O6]`

### Environment variables `[4.10]` (each documented in `.env.example`)

- **R-116** — `DATABASE_URL` — backend, Alembic, MCP indirect.
- **R-117** — `MCP_DATABASE_URL` — mcp_server only.
- **R-118** — `JWT_SECRET`, `JWT_EXPIRES_MINUTES`, `JWT_REFRESH_EXPIRES_MINUTES`.
- **R-119** — `ORDER_WEBHOOK_SECRET`, `INTERNAL_TOKEN`, `N8N_BASE_URL`, `N8N_INBOUND_TOKEN`.
- **R-120** — `CHECKIN_WAIT_MINUTES`, `NO_REPLY_TIMEOUT_MINUTES`, `AMBULANCE_ARRIVAL_SIM_SECONDS`.
- **R-121** — `EMBEDDINGS_PROVIDER`, `EMBEDDINGS_BASE_URL`, `EMBEDDINGS_MODEL`, `EMBEDDINGS_DIM`.
- **R-122** — `CORS_ORIGINS`, `NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_DEMO_BANNER`.
- **R-123** — `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`.
- **R-124** — `N8N_ENCRYPTION_KEY`, `DB_TYPE`, `DB_POSTGRESDB_*`, `WEBHOOK_URL`, `GENERIC_TIMEZONE`, `TZ`, `BACKEND_URL`, `N8N_BLOCK_ENV_ACCESS_IN_NODE=false`.
- **R-125** — `SUPABASE_DB_URL`, `SUPABASE_IMPORT_DB_URL`, `FEED_SOURCE_URL`.
- **R-126** — `LOG_FORMAT`, `LOG_LEVEL`, `SUMMARY_MODEL`, `DEMO_WALLET_START_PAISE`, `DEMO_CUSTOMER_PHONE`, `OLLAMA_MODELS`.

### Security, tests, demo

- **R-127** — CORS only `http://localhost:3000`; gitleaks before push. `[9.2]`
- **R-128** — `make test` runs pytest (unit+integration+replay+MCP+import), Vitest, Playwright journey. `[9.1]`
- **R-129** — Webhook replay fixtures: duplicate, out-of-order, delivered-before-placed. `[9.1]`
- **R-130** — Demo scripts 9.4.1–9.4.3 recordable with `CHECKIN_WAIT_MINUTES=1`. `[9.4]`
- **R-131** — UI built from [`docs/ui/UI Designs/*/code.html`](docs/ui/UI%20Designs/) + design system (MedQuick Clinical). `[O7]`
- **R-132** — Check-in web UI: buttons **1 / 2 / 3 only**; no “Other” button (parser keyword/digit-4 fallback for channels only). `[O2]`
- **R-133** — No mobile native app in scope. `[O8]`

---

## DOC OVERRIDES (O1–O8)

| Override | What changes vs PDF |
|----------|---------------------|
| **O1** | Adds **R-045** `GET /api/v1/checkins/by-code/{code}`; check-in page flow lookup-then-`POST .../reply`; logs **R-112**. |
| **O2** | **R-132** — web check-in UI 3 buttons; doc Section 8.1 four-button Stitch prompt overridden for production UI. |
| **O3** | **R-070** `PUT .../roles` full replace; **409** self-demotion; **R-113**; replaces doc “POST/PATCH roles”. |
| **O4** | **R-081–R-084** require `X-Internal-Token` on all `/webhooks/n8n/*` and `/internal/*`; **R-114**; orders webhook keeps HMAC only. |
| **O5** | **R-087**, **R-102** — `mcp_user` INSERT on four tables; overrides **Section 10.7 G2** (outbox-only INSERT). |
| **O6** | **R-078**, **R-115**, admin Sync logs Reprocess button on FAILED webhook rows only. |
| **O7** | **R-131** — faithful UI from `docs/ui/`. |
| **O8** | **R-133** — web only, no mobile app. |

---

## BUILD ORDER (milestones)

```mermaid
flowchart LR
  M1[M1_Infra_DB_Auth] --> M2[M2_Orders_SSE]
  M2 --> M3[M3_RAG]
  M3 --> M4[M4_Tickets_n8n]
  M4 --> M5[M5_Ambulance_Sheets_ERR]
  M5 --> M6[M6_MCP]
  M6 --> M7[M7_Web]
  M7 --> M8[M8_Feed_Supabase]
  M8 --> M9[M9_Hardening]
  M9 --> M10[M10_Demo_Videos]
```

| Milestone | Goal | R-items (summary) | Done when | Test commands |
|-----------|------|-------------------|-----------|---------------|
| **M1** | Compose, DB, seed, auth | R-001–R-015, R-035–R-037, R-085–R-086, R-116–R-126 (subset) | `startup.sh` twice identical; healthz ok; role 403/200 | `./scripts/startup.sh`; `curl localhost:8000/healthz`; `cd backend && uv run pytest tests/ -k auth -q` |
| **M2** | Order webhook + live alerts | R-016–R-018, R-048–R-049, R-079–R-080 | Simulator 202×2; SSE alert <2s; 409 delivered-before-placed | `pytest tests/ -k webhook -q`; `python scripts/simulate_orders.py --scenario insulin`; `curl -N -H "Authorization: Bearer $TOKEN" localhost:8000/api/v1/stream/alerts` |
| **M3** | RAG + call script | R-019–R-020, R-051, R-054–R-055, R-060, R-097–R-100 | `make ingest` idempotent; insulin query hits label | `make ingest`; `pytest tests/ -k rag -q`; `curl -H "Authorization: Bearer $TOKEN" "localhost:8000/api/v1/search-docs?q=insulin+storage"` |
| **M4** | Tickets, check-in, n8n backend | R-021–R-024, R-045–R-046, R-052–R-058, R-081–R-083, R-088–R-090, R-091–R-093 | WF1 manual with wait=1; reply parser 20+ tests; no-reply job | `pytest tests/unit/test_ticket_state.py tests/unit/test_replies.py -q`; `pytest tests/ -k checkin -q` |
| **M5** | Ambulance + WF3 + WF-ERR + error webhook | R-025–R-027, R-059–R-062, R-078, R-084, R-094–R-096 | Book idempotent; driver ARRIVED in 10s; Sheets row updates | `pytest tests/ -k ambulance -q`; manual n8n WF3/WF-ERR |
| **M6** | MCP server | R-028–R-029, R-101–R-104, R-087 | Inspector lists 4 tools; mcp_user UPDATE fails | `cd mcp_server && npx @modelcontextprotocol/inspector uv run server.py`; `pytest tests/ -k mcp -q` |
| **M7** | Next.js all roles | R-005–R-011, R-030–R-033, R-038–R-077 (UI), R-131–R-132 | Playwright happy path; Refresh never reloads | `cd web && pnpm test`; `pnpm exec playwright test`; `pnpm dev` |
| **M8** | Supabase Serendy feed | R-034, R-042–R-044, R-105–R-109 | `supabase test db`; import pytest green | `cd supabase && supabase test db`; `pytest supabase/tests/test_import_feed.py -q` |
| **M9** | CI + replay + docs | R-127–R-130, strip_credentials | `make test` green; gitleaks clean | `make test`; `gitleaks detect --source .` |
| **M10** | Videos + README links | R-130, K3 URLs | README links incognito | Manual record per 9.4 |

**Vinay manual inside M4–M5:** n8n UI E5–E6, E9, F2–F3 (credentials, WF exports, tunnel).

---

## FILES PER MILESTONE

| Milestone | Path | Reason |
|-----------|------|--------|
| M1 | [`docker-compose.yml`](docker-compose.yml) | db pgvector, api service |
| M1 | [`.env.example`](.env.example), [`.gitignore`](.gitignore) | safe defaults before code |
| M1 | [`scripts/startup.sh`](scripts/startup.sh), [`scripts/seed.py`](scripts/seed.py) | one-command demo boot |
| M1 | [`backend/`](backend/) skeleton, [`alembic/versions/0001_init.py`](backend/alembic/versions/0001_init.py), `0002_seed_roles.py` | schema + roles |
| M1 | [`backend/app/api/v1/auth.py`](backend/app/api/v1/auth.py), [`backend/app/core/logging.py`](backend/app/core/logging.py) | login + request_id logs |
| M2 | [`backend/app/webhooks/orders.py`](backend/app/webhooks/orders.py) | HMAC orders |
| M2 | [`backend/app/api/v1/stream.py`](backend/app/api/v1/stream.py), [`backend/app/services/alerts.py`](backend/app/services/alerts.py) | SSE + NOTIFY |
| M2 | [`scripts/simulate_orders.py`](scripts/simulate_orders.py) | demo order flow |
| M3 | [`scripts/docs_corpus/`](scripts/docs_corpus/), [`backend/app/rag/`](backend/app/rag/) | ingest + search |
| M3 | [`backend/app/api/v1/orders.py`](backend/app/api/v1/orders.py), [`tickets.py`](backend/app/api/v1/tickets.py) | call-script + symptom stream |
| M4 | [`backend/app/domain/ticket_state.py`](backend/app/domain/ticket_state.py), [`replies.py`](backend/app/domain/replies.py) | state machine + parser |
| M4 | [`backend/app/services/outbox.py`](backend/app/services/outbox.py), [`backend/app/jobs/scheduler.py`](backend/app/jobs/scheduler.py) | n8n + timeouts |
| M4 | [`backend/app/webhooks/n8n.py`](backend/app/webhooks/n8n.py), [`backend/app/api/v1/checkins.py`](backend/app/api/v1/checkins.py) | n8n + by-code **[O1]** |
| M4 | [`n8n/workflows/WF1-checkin.json`](n8n/workflows/WF1-checkin.json), `WF2-reply-router.json` | exports (Vinay activates) |
| M5 | [`backend/app/api/v1/ambulance.py`](backend/app/api/v1/ambulance.py), [`backend/app/services/ambulance.py`](backend/app/services/ambulance.py) | book + auto-assign |
| M5 | [`backend/app/api/v1/admin.py`](backend/app/api/v1/admin.py) | sync-logs + **reprocess [O6]** + **PUT roles [O3]** |
| M5 | `WF3-sheets-mirror.json`, `WF-ERR-error.json` | Sheets + errors |
| M6 | [`mcp_server/server.py`](mcp_server/server.py), [`backend/alembic/versions/0005_mcp_user.py`](backend/alembic/versions/0005_mcp_user.py) | MCP + grants **[O5]** |
| M6 | [`backend/app/shared/`](backend/app/shared/) | shared queries without loading FastAPI app |
| M7 | [`web/`](web/) Next.js app mirroring [`docs/ui/UI Designs/`](docs/ui/UI%20Designs/) | all role UIs **[O7]** |
| M7 | [`web/src/app/checkin/[code]/page.tsx`](web/src/app/checkin/[code]/page.tsx) | 3 buttons **[O2]** |
| M8 | [`supabase/`](supabase/) migrations, import, tests | Serendy module |
| M8 | [`backend/app/api/v1/feed.py`](backend/app/api/v1/feed.py), [`web/src/app/feed/page.tsx`](web/src/app/feed/page.tsx) | feed proxy |
| M9 | [`Makefile`](Makefile), [`.github/workflows/ci.yml`](.github/workflows/ci.yml), [`README.md`](README.md) | test matrix + docs |
| M9 | [`n8n/scripts/strip_credentials.py`](n8n/scripts/strip_credentials.py) | safe workflow exports |

---

## OPEN QUESTIONS

| Topic | Issue | Recommended answer |
|-------|--------|---------------------|
| **POST /webhooks/n8n/error** | Section 10.6 says “TBD who builds”; WF-ERR needs it | **Backend team (Cursor) implements in M5** alongside `sync_logs`; WF-ERR HTTP node calls it with `X-Internal-Token`. |
| **`n8n/scripts/strip_credentials.py`** | Listed in 4.11 / J2 but no build phase | **Build in M9** after Vinay says “go”; test-first; grep exports for secrets before commit. |
| **K3 video URLs** | Doc: “URLs TBD until recorded” | Vinay pastes Loom/YouTube links into README after M10; placeholders in README until then. |
| **J3 monorepo README link** | Application kit cross-links | Single root [`README.md`](README.md) per **9.6** with architecture PNG from `docs/diagrams/` or Drive; link to three demo videos when ready. |
| **Check-in UI 3 vs 4 buttons** | Stitch prompt 8.1 shows four buttons | **Follow O2** (3 buttons); keep parser digit **4 → OTHER** for WhatsApp/Telegram free text. |
| **Section 10.7 G2 vs 4.5** | G2 says INSERT only on `outbox` | **Follow O5** (INSERT on tickets, ticket_events, task_costs, outbox). |
| **`wallet_transactions.type`** | Section 5.2 `seed_credit/order_debit` vs Phase B prompt `debit/credit` | Use **doc 5.2** enum values in migrations + seed. |
| **`profiles` FK `auth.users`** | 5.5 shows Supabase Auth FK | **Doc 4.7**: `profiles.id` = backend `users.id`; migration uses backend UUID without Supabase Auth login for demo. |
| **Optional main-Postgres RLS** | 4.7 optional tickets RLS | **Skip for demo** unless time; rely on FastAPI `require_roles` + tests for 403s. |
| **`docs/_extracted_build_doc.txt`** | Created during planning read of PDF | Delete or gitignore; not part of deliverable runtime. |

---

## MANUAL STEPS FOR VINAY

| Step | Blocks |
|------|--------|
| Create empty GitHub repo; never commit `.env` | M1+ |
| Meta WhatsApp System User token + phone number ID in n8n | M4 E5–E6 (WF1 send) |
| Telegram bot token; user presses Start | M4 WF1/WF2 |
| Gmail + Google Sheets OAuth in n8n | M4 WF1, M5 WF3 |
| **cloudflared** tunnel → n8n; set `WEBHOOK_URL` | M4 E4 (WhatsApp/Telegram callbacks) |
| Register Meta webhook once to WF2 production URL | M4 E9 |
| Supabase cloud project; `supabase link`; set `serendy_app` / `serendy_importer` passwords in `.env` | M8 |
| `ollama pull nomic-embed-text` (or via startup.sh) | M3 |
| Claude Desktop `claude_desktop_config.json` for MCP (local only, gitignored) | M6 G3 |
| Record Looms 9.4.1–9.4.3; paste URLs (K3) | M10 |
| `gitleaks`, `make test`, manual PR/commit per 9.7 | M9+ |

---

## EXPECTED LOG LINES PER FLOW

Copy Section **2.7.3** tables verbatim in PLAN.md body (Flows 1–10). Additional override lines:

- **O1:** `INFO CHECKIN_CODE_LOOKUP` / `WARN CHECKIN_CODE_NOT_FOUND`
- **O3:** `INFO ROLES_UPDATED` (admin id, target id, old roles, new roles)
- **O4:** `WARN WEBHOOK_REJECTED` (bad/missing `X-Internal-Token` on internal/n8n routes)
- **O6:** `INFO WEBHOOK_REPROCESSED` / `ERROR WEBHOOK_REPROCESS_FAILED`

(Debug: grep by `request_id` or `ticket=T-17` per 2.7.4.)

---

## PROGRESS

| milestone | status | evidence |
|-----------|--------|----------|
| M1 | not started | |
| M2 | not started | |
| M3 | not started | |
| M4 | not started | |
| M5 | not started | |
| M6 | not started | |
| M7 | not started | |
| M8 | not started | |
| M9 | not started | |
| M10 | not started | |

---

**STOP** — No implementation code until you approve; then the agent writes **`PLAN.md`** only (per your STEP 0 instructions) or proceeds to build per your next message.
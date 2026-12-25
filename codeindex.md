# MedAssist code map

| Feature / Endpoint | File path |
|------------------|-----------|
| `GET /healthz` | `backend/app/main.py` |
| `POST /api/v1/auth/login` | `backend/app/api/v1/auth.py` |
| `POST /api/v1/auth/refresh` | `backend/app/api/v1/auth.py` |
| `GET /api/v1/me` | `backend/app/api/v1/me.py` |
| `GET /api/v1/alerts` | `backend/app/api/v1/alerts.py` + `backend/app/services/alerts.py` |
| `GET /api/v1/stream/alerts` | `backend/app/api/v1/stream.py` |
| `GET /api/v1/search-docs` | `backend/app/api/v1/search.py` + `backend/app/rag/search.py` |
| `GET /api/v1/orders/{id}/call-script` | `backend/app/api/v1/orders.py` |
| `POST /api/v1/tickets/{id}/symptoms` | `backend/app/api/v1/tickets.py` |
| `POST /api/v1/tickets/{id}/symptoms/stream` | `backend/app/api/v1/tickets.py` |
| RAG ingest (`make ingest`) | `backend/app/rag/ingest.py`, `scripts/docs_corpus/` |
| Ticket state + reply parser | `backend/app/domain/ticket_state.py`, `backend/app/domain/replies.py` |
| Ticket transitions + WF3 outbox | `backend/app/services/ticket_transitions.py`, `backend/app/services/ticket_mirror.py` |
| `POST /api/v1/calls/{id}/start` / `complete` | `backend/app/api/v1/calls.py`, `backend/app/services/calls.py` |
| `GET /api/v1/checkins/by-code/{code}` | `backend/app/api/v1/checkins.py` |
| `POST /api/v1/checkins/{id}/reply` | `backend/app/api/v1/checkins.py` |
| `GET /api/v1/tickets` | `backend/app/api/v1/tickets.py` + `backend/app/services/tickets.py` |
| `GET /api/v1/tickets/{id}` | `backend/app/api/v1/tickets.py` + `backend/app/services/tickets.py` |
| `POST /api/v1/tickets/{id}/transition` | `backend/app/api/v1/tickets.py` |
| `GET /internal/checkins/{id}` | `backend/app/api/internal.py` |
| `POST /webhooks/n8n/*` | `backend/app/webhooks/n8n.py` |
| Outbox + scheduler | `backend/app/services/outbox.py`, `backend/app/jobs/scheduler.py` |
| n8n credential stripper | `n8n/scripts/strip_credentials.py` |
| `POST /webhooks/orders` | `backend/app/webhooks/orders.py` + `backend/app/services/order_webhook.py` |
| Order simulator | `scripts/simulate_orders.py` |
| DB schema `0001_init` | `backend/alembic/versions/0001_init.sql` |
| Seed demo data | `scripts/seed.py` |
| One-command boot | `scripts/startup.sh` |
| Docker stack (db, api, n8n, ollama) | `docker-compose.yml` |
| `POST /api/v1/tickets/{id}/ambulance-requests` | `backend/app/api/v1/ambulance.py` + `backend/app/services/ambulance.py` |
| `GET /api/v1/ambulance-requests?mine=true` | `backend/app/api/v1/ambulance.py` |
| `POST /api/v1/ambulance-requests/{id}/status` | `backend/app/api/v1/ambulance.py` + `backend/app/services/ambulance.py` |
| Haversine driver assign (R-148) | `backend/app/domain/geo.py` |
| Alembic `0003_ambulance_sync_logs` | `backend/alembic/versions/0003_ambulance_sync_logs.py` |
| `POST /webhooks/n8n/error` | `backend/app/webhooks/n8n.py` |
| `POST /api/v1/admin/sync-logs/{id}/reprocess` | `backend/app/api/v1/admin.py` + `backend/app/services/webhook_reprocess.py` |
| Driver location simulator | `scripts/simulate_drivers.py` |
| WF3 Sheets mirror / WF-ERR | `n8n/workflows/WF3-sheets-mirror.json`, `n8n/workflows/WF-ERR-error.json` |
| MCP stdio server (4 tools) | `mcp_server/server.py`, `backend/app/mcp/tool_impl.py` |
| `create_automation_ticket` service | `backend/app/services/automation_tickets.py` |
| Task cost rows + `TASK_COST_RECORDED` (R-029) | `backend/app/services/task_costs.py` |
| Customer catalog / wallet / place order | `backend/app/api/v1/shop.py`, `backend/app/services/wallet.py` |
| Rider deliveries | `backend/app/api/v1/deliveries.py`, `backend/app/services/deliveries.py` |
| Store operator orders | `backend/app/api/v1/store.py`, `backend/app/services/store_ops.py` |
| Admin users/medicines/docs/sync-logs | `backend/app/api/v1/admin.py` |
| `GET /api/v1/orders/{id}` RBAC | `backend/app/services/orders_read.py` |
| Alembic `0005_mcp_user_insert_sequences` | `backend/alembic/versions/0005_mcp_user_insert_sequences.py` |
| Frozen OpenAPI snapshot | `docs/openapi.json` |
| Alembic `0004_mcp_user` (O5) | `backend/alembic/versions/0004_mcp_user.py` |
| Next.js web (M7) auth + role pages | `web/src/app/`, `web/src/lib/api/client.ts`, `web/src/lib/session.ts` |
| RefreshButton + IST label (R-138) | `web/src/components/RefreshButton.tsx` |
| WhatsApp off switch (O10, `WHATSAPP_ENABLED`) | `backend/app/services/checkin_channels.py`, `backend/app/webhooks/n8n.py`, `n8n/workflows/WF1-checkin.json` |
| Customer check-in UI (3 buttons, R-132) | `web/src/app/checkin/[code]/page.tsx` |
| Serendy Supabase migrations + RLS | `supabase/migrations/20260215120001_init_areas_profiles.sql` … `20260215120006_area_feed_view.sql` |
| `GET /api/v1/feed` (+ save/unsave) | `backend/app/api/v1/feed.py`, `backend/app/services/feed.py`, `backend/app/supabase_db.py` |
| Feed import (Flow 8) | `supabase/import/import_feed.py` |
| Customer area feed UI (M8) | `web/src/app/feed/page.tsx` || Ambulance booking sheet (MA-011, design 8.5) | `web/src/components/AmbulanceBookingSheet.tsx`, opened from `web/src/app/tickets/[id]/page.tsx` |
| Driver page (MA-011, design 8.7) | `web/src/app/driver/page.tsx` |
| Rider page (MA-011, design 8.8) | `web/src/app/rider/page.tsx` |
| Store board (MA-011, design 8.9) | `web/src/app/store/page.tsx` |
| Route-guard probes `nav-probe-rider/driver/store` | `web/src/components/AppShell.tsx`; guard blanks forbidden pages in `web/src/components/RouteGuard.tsx` |
| MA-011 e2e + role fixtures | `web/e2e/stories/MA-011-design-gaps.spec.ts`, `web/e2e/fixtures/role-precondition.ts` |

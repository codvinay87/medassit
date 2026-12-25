# MedAssist Backlog

Source: QA & UI design match report of 20 Dec 2026 (repo commit `857370d`). Priorities: P0 = blocks a demo flow, P1 = important gap, P2 = polish.

| ID | Title | Source | Priority | Sprint | Status |
|---|---|---|---|---|---|
| [MA-001](stories/MA-001.md) | Admin login lands on `/admin` + live admin actions | BUG-H1, BUG-H4 | P0 | 1 | Done |
| [MA-002](stories/MA-002.md) | Customer `/shop` shows all 30 seeded medicines, 8 life-saving badges, wallet order | BUG-H2 | P0 | 1 | Done |
| [MA-003](stories/MA-003.md) | Medical Support `/calls/[orderId]` RAG symptom guidance, outcome, summary, no Cmd/Ctrl+C hijack | BUG-H3 | P0 | 1 | Done |
| [MA-004](stories/MA-004.md) | Scheduler `_no_reply_escalation` advisory lock leak fix | BUG-C1 | P0 | 1 | Done |
| [MA-005](stories/MA-005.md) | Ticket detail `/tickets/[id]`: timeline, messages, symptoms, AI summary, resend check-in, callback done, close | BUG-H4 | P1 | 2 | Done |
| [MA-006](stories/MA-006.md) | n8n reply webhook returns 422 instead of 500 when `provider_message_id` is missing | BUG-M1 | P1 | 2 | Done |
| [MA-007](stories/MA-007.md) | Admin sync-log reprocess returns 400/422 instead of 500 on malformed payload | BUG-M2 | P1 | 2 | Done |
| [MA-008](stories/MA-008.md) | Portable `GRANT SELECT ON public.area_feed TO authenticated` | BUG-M3 | P2 | 2 | Done |
| [MA-009](stories/MA-009.md) | Inter / JetBrains Mono fonts load (move CSS `@import` before `@tailwind`) | BUG-M4 | P2 | 2 | Done |
| [MA-010](stories/MA-010.md) | `/feed` tab and Save buttons meet 48px touch target | BUG-L1 | P2 | 2 | Done |
| [MA-011](stories/MA-011.md) | Design gaps: ambulance booking sheet, driver/rider/store layouts | UI audit rows 9, 11–13 | P2 | 2 | Done |

Use `/product-owner` to turn a backlog row into a full story with `/write-story`.

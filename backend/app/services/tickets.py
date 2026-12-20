from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.orm import Session

IST = ZoneInfo("Asia/Kolkata")


def list_tickets(
    db: Session,
    *,
    statuses: list[str] | None,
    assigned_to: UUID | None,
    date_filter: str | None,
) -> list[dict[str, Any]]:
    clauses = ["1=1"]
    params: dict[str, Any] = {}
    if statuses:
        clauses.append("t.status = ANY(:statuses)")
        params["statuses"] = statuses
    if assigned_to is not None:
        clauses.append("t.assigned_agent_id = :aid")
        params["aid"] = assigned_to
    if date_filter == "today":
        start_ist = datetime.now(IST).replace(hour=0, minute=0, second=0, microsecond=0)
        end_ist = start_ist + timedelta(days=1)
        params["start"] = start_ist.astimezone(UTC)
        params["end"] = end_ist.astimezone(UTC)
        clauses.append("t.opened_at >= :start AND t.opened_at < :end")

    where = " AND ".join(clauses)
    rows = db.execute(
        text(
            f"""
            SELECT
              t.id, t.ticket_no, t.order_id, t.type, t.status, t.priority,
              t.assigned_agent_id, t.opened_at, t.updated_at,
              o.external_order_id AS order_no
            FROM tickets t
            JOIN orders o ON o.id = t.order_id
            WHERE {where}
            ORDER BY t.priority DESC, t.opened_at DESC
            LIMIT 200
            """
        ),
        params,
    ).mappings().all()
    return [_ticket_row(r) for r in rows]


def get_ticket_detail(db: Session, ticket_id: UUID) -> dict[str, Any] | None:
    row = db.execute(
        text(
            """
            SELECT
              t.id, t.ticket_no, t.order_id, t.call_id, t.type, t.status, t.priority,
              t.assigned_agent_id, t.source, t.opened_at, t.closed_at, t.updated_at,
              o.external_order_id AS order_no
            FROM tickets t
            JOIN orders o ON o.id = t.order_id
            WHERE t.id = :id
            """
        ),
        {"id": ticket_id},
    ).mappings().fetchone()
    if row is None:
        return None

    timeline = db.execute(
        text(
            """
            SELECT id, from_status, to_status, actor_type, actor_id, reason, created_at
            FROM ticket_events
            WHERE ticket_id = :tid
            ORDER BY created_at ASC, id ASC
            """
        ),
        {"tid": ticket_id},
    ).mappings().all()
    messages = db.execute(
        text(
            """
            SELECT id, channel, direction, body_preview, status, provider_message_id, created_at
            FROM messages
            WHERE ticket_id = :tid
            ORDER BY created_at ASC
            """
        ),
        {"tid": ticket_id},
    ).mappings().all()
    costs = db.execute(
        text(
            """
            SELECT id, cost_type, quantity, unit_cost_inr, amount_inr, ref_id, created_at
            FROM task_costs
            WHERE ticket_id = :tid
            ORDER BY created_at ASC
            """
        ),
        {"tid": ticket_id},
    ).mappings().all()

    return {
        "ticket": _ticket_row(row),
        "timeline": [_event_row(e) for e in timeline],
        "messages": [_message_row(m) for m in messages],
        "costs": [_cost_row(c) for c in costs],
    }


def _ticket_row(r) -> dict[str, Any]:
    return {
        "id": str(r["id"]),
        "ticket_no": r["ticket_no"],
        "order_id": str(r["order_id"]),
        "order_no": r["order_no"],
        "type": r["type"],
        "status": r["status"],
        "priority": r["priority"],
        "assigned_agent_id": str(r["assigned_agent_id"]) if r.get("assigned_agent_id") else None,
        "opened_at": r["opened_at"].isoformat() if r.get("opened_at") else None,
        "updated_at": r["updated_at"].isoformat() if r.get("updated_at") else None,
        "call_id": str(r["call_id"]) if r.get("call_id") else None,
        "source": r.get("source"),
        "closed_at": r["closed_at"].isoformat() if r.get("closed_at") else None,
    }


def _event_row(e) -> dict[str, Any]:
    return {
        "id": e["id"],
        "from_status": e["from_status"],
        "to_status": e["to_status"],
        "actor_type": e["actor_type"],
        "actor_id": str(e["actor_id"]) if e.get("actor_id") else None,
        "reason": e.get("reason"),
        "created_at": e["created_at"].isoformat(),
    }


def _message_row(m) -> dict[str, Any]:
    return {
        "id": str(m["id"]),
        "channel": m["channel"],
        "direction": m["direction"],
        "body_preview": m.get("body_preview"),
        "status": m["status"],
        "provider_message_id": m.get("provider_message_id"),
        "created_at": m["created_at"].isoformat(),
    }


def _cost_row(c) -> dict[str, Any]:
    return {
        "id": str(c["id"]),
        "cost_type": c["cost_type"],
        "quantity": float(c["quantity"]),
        "unit_cost_inr": float(c["unit_cost_inr"]),
        "amount_inr": float(c["amount_inr"]),
        "ref_id": c.get("ref_id"),
        "created_at": c["created_at"].isoformat(),
    }
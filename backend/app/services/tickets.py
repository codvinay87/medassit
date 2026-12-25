from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.logging import log_event
from app.services.checkin_channels import attach_delivery_channels
from app.services.checkins import schedule_checkin
from app.services.outbox import enqueue_outbox
from app.shared.errors import AppError

logger = logging.getLogger("medassist")
settings = get_settings()
IST = ZoneInfo("Asia/Kolkata")

_RESEND_CHECKIN_STATUSES = frozenset({"OPEN", "CHECKIN_SENT", "NEEDS_CALLBACK"})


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
    symptoms = db.execute(
        text(
            """
            SELECT id, text, severity, created_at
            FROM symptom_logs
            WHERE ticket_id = :tid
            ORDER BY created_at ASC, id ASC
            """
        ),
        {"tid": ticket_id},
    ).mappings().all()

    return {
        "ticket": _ticket_row(row),
        "timeline": [_event_row(e) for e in timeline],
        "messages": [_message_row(m) for m in messages],
        "costs": [_cost_row(c) for c in costs],
        "symptoms": [_symptom_row(s) for s in symptoms],
    }


def resend_checkin(db: Session, ticket_id: UUID) -> dict[str, str]:
    ticket = db.execute(
        text(
            """
            SELECT t.id, t.ticket_no, t.status, t.order_id
            FROM tickets t
            WHERE t.id = :id
            FOR UPDATE
            """
        ),
        {"id": ticket_id},
    ).mappings().fetchone()
    if ticket is None:
        raise AppError("TICKET_NOT_FOUND", "Ticket not found", 404)
    if ticket["status"] not in _RESEND_CHECKIN_STATUSES:
        raise AppError(
            "CHECKIN_RESEND_NOT_ALLOWED",
            "Check-in cannot be resent in the current ticket status",
            409,
        )

    checkin_id, session_code, _scheduled = schedule_checkin(db, ticket_id=ticket_id)
    order_row = db.execute(
        text(
            """
            SELECT o.external_order_id, u.full_name, u.phone_e164, u.email, u.telegram_chat_id,
                   a.name AS area_name
            FROM orders o
            JOIN users u ON u.id = o.customer_id
            JOIN addresses addr ON addr.id = o.address_id
            JOIN areas a ON a.id = addr.area_id
            WHERE o.id = :oid
            """
        ),
        {"oid": ticket["order_id"]},
    ).mappings().fetchone()
    meds = db.execute(
        text(
            """
            SELECT m.name FROM order_items oi
            JOIN medicines m ON m.id = oi.medicine_id
            WHERE oi.order_id = :oid
            """
        ),
        {"oid": ticket["order_id"]},
    ).scalars().all()
    payload = {
        "idempotency_key": f"checkin:{checkin_id}",
        "checkin_id": str(checkin_id),
        "ticket_id": str(ticket_id),
        "ticket_no": ticket["ticket_no"],
        "session_code": session_code,
        "wait_minutes": settings.checkin_wait_minutes,
        "customer": {
            "first_name": (order_row["full_name"] or "there").split()[0],
            "phone_e164": order_row["phone_e164"],
            "email": order_row["email"],
            "telegram_chat_id": order_row["telegram_chat_id"],
            "preferred_channel": "whatsapp",
        },
        "order": {
            "order_no": order_row["external_order_id"],
            "medicine_names": list(meds),
            "area": order_row["area_name"],
            "internal_notes": "scrub in n8n",
        },
    }
    enqueue_outbox(db, "checkin.start", attach_delivery_channels(payload))
    log_event(
        logger,
        logging.INFO,
        "CHECKIN_RESENT",
        f"Check-in resent for ticket {ticket['ticket_no']} (new code {session_code}).",
        ticket_id=str(ticket_id),
    )
    return {"checkin_id": str(checkin_id), "session_code": session_code}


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


def _symptom_row(s) -> dict[str, Any]:
    return {
        "id": str(s["id"]),
        "text": s["text"],
        "severity": s["severity"],
        "created_at": s["created_at"].isoformat(),
    }
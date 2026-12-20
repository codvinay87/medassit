"""Shared automation ticket creation (dashboard + MCP) — PLAN §4.5."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.services.checkin_channels import attach_delivery_channels
from app.services.checkins import schedule_checkin
from app.services.outbox import enqueue_outbox
from app.shared.errors import AppError

logger = logging.getLogger("medassist")
settings = get_settings()
IST = ZoneInfo("Asia/Kolkata")

_TICKET_STATUS: dict[str, str] = {
    "CHECKIN": "OPEN",
    "CALLBACK": "NEEDS_CALLBACK",
    "AMBULANCE": "ESCALATED",
}


def _default_idempotency_key(order_no: str, ticket_type: str) -> str:
    day = datetime.now(IST).date().isoformat()
    return f"mcp:{order_no}:{ticket_type}:{day}"


def _next_ticket_no(db: Session) -> str:
    seq = db.execute(text("SELECT nextval('ticket_no_seq')")).scalar_one()
    return f"TKT-{int(seq):06d}"


def create_automation_ticket(
    db: Session,
    *,
    order_no: str,
    ticket_type: str,
    reason: str,
    wait_minutes: int | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    if ticket_type not in _TICKET_STATUS:
        raise AppError("VALIDATION_ERROR", f"Invalid ticket type {ticket_type}", 422)
    if len(reason) > 500:
        raise AppError("VALIDATION_ERROR", "reason max 500 chars", 422)

    key = idempotency_key or _default_idempotency_key(order_no, ticket_type)
    cached = db.execute(
        text("SELECT response_body FROM idempotency_keys WHERE key = :k"),
        {"k": key},
    ).scalar_one_or_none()
    if cached is not None:
        body = cached if isinstance(cached, dict) else json.loads(cached)
        return {**body, "duplicate": True}

    order = db.execute(
        text(
            """
            SELECT o.id, o.customer_id
            FROM orders o
            WHERE o.external_order_id = :no
            """
        ),
        {"no": order_no},
    ).mappings().fetchone()
    if order is None:
        raise AppError("ORDER_NOT_FOUND", f"Unknown order {order_no}", 404)

    existing = db.execute(
        text(
            """
            SELECT ticket_no, status FROM tickets
            WHERE order_id = :oid AND type = :typ
              AND status NOT IN ('CLOSED', 'CANCELLED')
            LIMIT 1
            """
        ),
        {"oid": order["id"], "typ": ticket_type},
    ).mappings().fetchone()
    if existing:
        tid = db.execute(
            text("SELECT id FROM tickets WHERE ticket_no = :no"),
            {"no": existing["ticket_no"]},
        ).scalar_one()
        out = {
            "ticket_id": str(tid),
            "ticket_no": existing["ticket_no"],
            "status": existing["status"],
            "checkin_scheduled_for": None,
            "n8n_triggered": False,
            "duplicate": True,
        }
        return out

    status = _TICKET_STATUS[ticket_type]
    ticket_no = _next_ticket_no(db)
    ticket_id = db.execute(
        text(
            """
            INSERT INTO tickets (ticket_no, order_id, type, status, source, priority)
            VALUES (:no, :oid, :typ, :st, 'mcp', 'HIGH')
            RETURNING id
            """
        ),
        {"no": ticket_no, "oid": order["id"], "typ": ticket_type, "st": status},
    ).scalar_one()
    db.execute(
        text(
            """
            INSERT INTO ticket_events (ticket_id, from_status, to_status, actor_type, reason)
            VALUES (:tid, NULL, :st, 'mcp', :reason)
            """
        ),
        {"tid": ticket_id, "st": status, "reason": reason},
    )

    checkin_scheduled_for: str | None = None
    n8n_triggered = False
    wait = wait_minutes if wait_minutes is not None else settings.checkin_wait_minutes

    if ticket_type == "CHECKIN":
        checkin_id, session_code, scheduled = schedule_checkin(db, ticket_id=ticket_id, wait_minutes=wait)
        checkin_scheduled_for = scheduled.isoformat()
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
            {"oid": order["id"]},
        ).mappings().fetchone()
        meds = db.execute(
            text(
                """
                SELECT m.name FROM order_items oi
                JOIN medicines m ON m.id = oi.medicine_id
                WHERE oi.order_id = :oid
                """
            ),
            {"oid": order["id"]},
        ).scalars().all()
        payload = {
            "idempotency_key": f"checkin:{checkin_id}",
            "checkin_id": str(checkin_id),
            "ticket_id": str(ticket_id),
            "ticket_no": ticket_no,
            "session_code": session_code,
            "wait_minutes": wait,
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
        n8n_triggered = True

    response = {
        "ticket_id": str(ticket_id),
        "ticket_no": ticket_no,
        "status": status,
        "checkin_scheduled_for": checkin_scheduled_for,
        "n8n_triggered": n8n_triggered,
        "duplicate": False,
    }
    db.execute(
        text(
            """
            INSERT INTO idempotency_keys (key, response_body)
            VALUES (:k, CAST(:body AS jsonb))
            """
        ),
        {"k": key, "body": json.dumps(response)},
    )
    return response
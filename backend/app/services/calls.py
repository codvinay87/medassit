from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.logging import log_event
from app.services.ticket_transitions import apply_transition
from app.services.checkins import schedule_checkin
from app.services.checkin_channels import attach_delivery_channels
from app.services.outbox import enqueue_outbox
from app.shared.errors import AppError

logger = logging.getLogger("medassist")
settings = get_settings()


def _next_ticket_no(db: Session) -> str:
    seq = db.execute(text("SELECT nextval('ticket_no_seq')")).scalar_one()
    return f"TKT-{int(seq):06d}"


def start_call(db: Session, call_id: UUID, agent_id: UUID) -> UUID:
    call = db.execute(
        text("SELECT id, order_id, status FROM calls WHERE id = :id FOR UPDATE"),
        {"id": call_id},
    ).fetchone()
    if call is None:
        raise AppError("CALL_NOT_FOUND", "Call not found", 404)
    if call.status == "COMPLETED":
        raise AppError("CALL_ALREADY_COMPLETED", "Call already completed", 409)

    existing = db.execute(
        text(
            """
            SELECT id FROM tickets
            WHERE call_id = :cid AND status NOT IN ('CLOSED', 'CANCELLED')
            """
        ),
        {"cid": call_id},
    ).scalar_one_or_none()
    if existing:
        db.execute(
            text(
                """
                UPDATE calls SET status = 'IN_PROGRESS', agent_id = :aid,
                  started_at = COALESCE(started_at, now()), updated_at = now()
                WHERE id = :id
                """
            ),
            {"aid": agent_id, "id": call_id},
        )
        return existing

    ticket_no = _next_ticket_no(db)
    ticket_id = db.execute(
        text(
            """
            INSERT INTO tickets (ticket_no, order_id, call_id, type, status, assigned_agent_id, source)
            VALUES (:no, :oid, :cid, 'CHECKIN', 'OPEN', :aid, 'dashboard')
            RETURNING id
            """
        ),
        {"no": ticket_no, "oid": call.order_id, "cid": call_id, "aid": agent_id},
    ).scalar_one()
    db.execute(
        text(
            """
            UPDATE calls
            SET status = 'IN_PROGRESS', agent_id = :aid,
                started_at = now(), updated_at = now()
            WHERE id = :id
            """
        ),
        {"aid": agent_id, "id": call_id},
    )
    log_event(
        logger,
        logging.INFO,
        "CALL_STARTED",
        f"Call {call_id} started for order {_order_no(db, call.order_id)}; ticket opened",
        ticket_id=str(ticket_id),
    )
    return ticket_id


def _order_no(db: Session, order_id: UUID) -> str:
    return db.execute(
        text("SELECT external_order_id FROM orders WHERE id = :id"),
        {"id": order_id},
    ).scalar_one()


def complete_call(
    db: Session,
    call_id: UUID,
    agent_id: UUID,
    *,
    outcome: str,
    symptom_ids: list[UUID] | None = None,
    notes: str | None = None,
) -> dict:
    if outcome not in ("reached_ok", "reached_concern", "not_reachable"):
        raise AppError("INVALID_OUTCOME", "Invalid call outcome", 422)

    call = db.execute(
        text("SELECT id, order_id, status FROM calls WHERE id = :id FOR UPDATE"),
        {"id": call_id},
    ).fetchone()
    if call is None:
        raise AppError("CALL_NOT_FOUND", "Call not found", 404)
    if call.status == "COMPLETED":
        raise AppError("CALL_ALREADY_COMPLETED", "Call already completed", 409)

    ticket_id = db.execute(
        text(
            """
            SELECT id FROM tickets
            WHERE call_id = :cid AND status NOT IN ('CLOSED', 'CANCELLED')
            """
        ),
        {"cid": call_id},
    ).scalar_one_or_none()
    if ticket_id is None:
        raise AppError("TICKET_NOT_FOUND", "Start the call before completing", 409)

    checkin_id = None
    session_code = None
    if outcome == "not_reachable":
        apply_transition(
            db,
            ticket_id,
            "call_not_reachable",
            actor_type="agent",
            actor_id=agent_id,
            reason=notes,
        )
    else:
        checkin_id, session_code, scheduled = schedule_checkin(db, ticket_id=ticket_id)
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
            {"oid": call.order_id},
        ).mappings().fetchone()
        ticket_no = db.execute(
            text("SELECT ticket_no FROM tickets WHERE id = :id"),
            {"id": ticket_id},
        ).scalar_one()
        meds = db.execute(
            text(
                """
                SELECT m.name FROM order_items oi
                JOIN medicines m ON m.id = oi.medicine_id
                WHERE oi.order_id = :oid
                """
            ),
            {"oid": call.order_id},
        ).scalars().all()
        payload = {
            "idempotency_key": f"checkin:{checkin_id}",
            "checkin_id": str(checkin_id),
            "ticket_id": str(ticket_id),
            "ticket_no": ticket_no,
            "session_code": session_code,
            "wait_minutes": settings.checkin_wait_minutes,
            "customer": {
                "first_name": order_row["full_name"].split()[0],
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

    if symptom_ids:
        db.execute(
            text(
                """
                UPDATE symptom_logs SET ticket_id = :tid
                WHERE id = ANY(CAST(:ids AS uuid[])) AND ticket_id = :tid
                """
            ),
            {"tid": ticket_id, "ids": symptom_ids},
        )

    db.execute(
        text(
            """
            UPDATE calls
            SET status = 'COMPLETED', outcome = :out, notes = :notes,
                ended_at = now(), updated_at = now()
            WHERE id = :id
            """
        ),
        {"out": outcome, "notes": notes, "id": call_id},
    )

    order_no = db.execute(
        text("SELECT external_order_id FROM orders WHERE id = :id"),
        {"id": call.order_id},
    ).scalar_one()
    log_event(
        logger,
        logging.INFO,
        "CALL_COMPLETED",
        f"Call {call_id} completed with outcome {outcome}",
        ticket_id=str(ticket_id),
    )
    return {
        "ticket_id": str(ticket_id),
        "checkin_id": str(checkin_id) if checkin_id else None,
        "session_code": session_code,
    }
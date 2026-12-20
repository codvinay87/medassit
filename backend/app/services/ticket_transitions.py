from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.domain.ticket_state import (
    InvalidTransition,
    TransitionResult,
    next_status,
)
from app.services.ticket_mirror import enqueue_ticket_status_mirror
from app.shared.errors import AppError


def apply_transition(
    db: Session,
    ticket_id: UUID,
    event: str,
    *,
    actor_type: str,
    actor_id: UUID | None = None,
    reason: str | None = None,
) -> TransitionResult:
    """Persist ticket status change + ticket_events + ticket.status outbox (same transaction)."""
    row = db.execute(
        text("SELECT status FROM tickets WHERE id = :id FOR UPDATE"),
        {"id": ticket_id},
    ).fetchone()
    if row is None:
        raise AppError("TICKET_NOT_FOUND", "Ticket not found", 404)
    from_status = row.status
    to_status = next_status(from_status, event)
    updated = db.execute(
        text(
            """
            UPDATE tickets
            SET status = :to_st, updated_at = now(),
                closed_at = CASE WHEN :to_st = 'CLOSED' THEN now() ELSE closed_at END
            WHERE id = :id AND status = :from_st
            RETURNING id
            """
        ),
        {"id": ticket_id, "from_st": from_status, "to_st": to_status},
    ).fetchone()
    if updated is None:
        raise InvalidTransition(from_status, event)
    db.execute(
        text(
            """
            INSERT INTO ticket_events (ticket_id, from_status, to_status, actor_type, actor_id, reason)
            VALUES (:tid, :from_st, :to_st, :actor_type, :actor_id, :reason)
            """
        ),
        {
            "tid": ticket_id,
            "from_st": from_status,
            "to_st": to_status,
            "actor_type": actor_type,
            "actor_id": actor_id,
            "reason": reason,
        },
    )
    enqueue_ticket_status_mirror(
        db,
        ticket_id,
        previous_status=from_status,
        new_status=to_status,
        actor_type=actor_type,
        actor_id=actor_id,
    )
    return TransitionResult(ticket_id=ticket_id, from_status=from_status, to_status=to_status)
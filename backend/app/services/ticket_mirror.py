from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.outbox import enqueue_outbox


def _changed_by_label(db: Session, *, actor_type: str, actor_id: UUID | None) -> str:
    if actor_type == "agent" and actor_id:
        email = db.execute(
            text("SELECT email FROM users WHERE id = :id"),
            {"id": actor_id},
        ).scalar_one_or_none()
        if email:
            return email
    if actor_type in ("n8n", "scheduler", "system"):
        return "system"
    return actor_type


def enqueue_ticket_status_mirror(
    db: Session,
    ticket_id: UUID,
    *,
    previous_status: str,
    new_status: str,
    actor_type: str,
    actor_id: UUID | None = None,
) -> None:
    if previous_status == new_status:
        return
    row = db.execute(
        text(
            """
            SELECT t.ticket_no, a.name AS area_name
            FROM tickets t
            JOIN orders o ON o.id = t.order_id
            JOIN addresses addr ON addr.id = o.address_id
            JOIN areas a ON a.id = addr.area_id
            WHERE t.id = :id
            """
        ),
        {"id": ticket_id},
    ).mappings().fetchone()
    if row is None:
        return
    payload = {
        "ticket_no": row["ticket_no"],
        "status": new_status,
        "previous_status": previous_status,
        "changed_at": datetime.now(UTC).isoformat(),
        "changed_by": _changed_by_label(db, actor_type=actor_type, actor_id=actor_id),
        "area": row["area_name"],
    }
    enqueue_outbox(db, "ticket.status", payload)
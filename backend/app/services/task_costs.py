"""Record per-ticket costs from rates table (R-029)."""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import log_event

logger = logging.getLogger("medassist")

CHANNEL_COST_TYPE = {
    "whatsapp": "whatsapp_message",
    "telegram": "telegram_message",
    "gmail": "gmail",
    "email": "gmail",
}


def estimate_embedding_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def record_task_cost(
    db: Session,
    *,
    ticket_id: UUID | None,
    cost_type: str,
    quantity: float,
    ref_id: str | None = None,
    ticket_label: str | None = None,
) -> UUID:
    unit = db.execute(
        text(
            """
            SELECT unit_cost_inr FROM cost_rates
            WHERE cost_type = :ct AND effective_from <= CURRENT_DATE
            ORDER BY effective_from DESC
            LIMIT 1
            """
        ),
        {"ct": cost_type},
    ).scalar_one_or_none()
    unit_f = float(unit) if unit is not None else 0.0
    amount = round(unit_f * quantity, 4)
    row = db.execute(
        text(
            """
            INSERT INTO task_costs (ticket_id, cost_type, quantity, unit_cost_inr, amount_inr, ref_id)
            VALUES (:tid, :ct, :qty, :unit, :amt, :ref)
            ON CONFLICT (cost_type, ref_id) WHERE ref_id IS NOT NULL DO NOTHING
            RETURNING id
            """
        ),
        {
            "tid": ticket_id,
            "ct": cost_type,
            "qty": quantity,
            "unit": unit_f,
            "amt": amount,
            "ref": ref_id,
        },
    ).fetchone()
    if row is None and ref_id:
        existing = db.execute(
            text(
                """
                SELECT id FROM task_costs
                WHERE cost_type = :ct AND ref_id = :ref
                LIMIT 1
                """
            ),
            {"ct": cost_type, "ref": ref_id},
        ).scalar_one_or_none()
        if existing is not None:
            return existing
    if row is None:
        raise RuntimeError("task_cost insert failed without conflict row")
    cost_id = row[0]
    if ticket_label:
        subject = f"ticket {ticket_label}"
    elif ticket_id:
        subject = f"ticket {ticket_id}"
    else:
        subject = "library ingest"
    unit_word = "units" if quantity != 1 else "unit"
    log_event(
        logger,
        logging.INFO,
        "TASK_COST_RECORDED",
        f"Recorded {cost_type} cost ₹{amount:.2f} for {subject} ({quantity:g} {unit_word})",
        ticket_id=str(ticket_id) if ticket_id else None,
    )
    return cost_id


def record_outbound_message_cost(
    db: Session,
    *,
    ticket_id: UUID,
    channel: str,
    provider_message_id: str | None = None,
    ticket_label: str | None = None,
) -> UUID | None:
    cost_type = CHANNEL_COST_TYPE.get((channel or "").lower())
    if not cost_type:
        return None
    ref = provider_message_id or None
    if ref:
        seen = db.execute(
            text(
                """
                SELECT 1 FROM task_costs
                WHERE ticket_id = :tid AND cost_type = :ct AND ref_id = :ref
                LIMIT 1
                """
            ),
            {"tid": ticket_id, "ct": cost_type, "ref": ref},
        ).scalar_one_or_none()
        if seen:
            return None
    return record_task_cost(
        db,
        ticket_id=ticket_id,
        cost_type=cost_type,
        quantity=1,
        ref_id=ref,
        ticket_label=ticket_label,
    )
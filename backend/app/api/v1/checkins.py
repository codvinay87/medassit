from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import log_event
from app.db import get_db
from app.services.reply_processor import process_inbound_reply
from app.shared.deps import CurrentUser, get_current_user
from app.shared.errors import AppError

router = APIRouter(prefix="/checkins", tags=["checkins"])
logger = logging.getLogger("medassist")


@router.get("/by-code/{code}")
def lookup_by_code(
    code: str,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    row = db.execute(
        text(
            """
            SELECT c.id, c.status, c.ticket_id, c.scheduled_for AS expires_at
            FROM checkins c
            JOIN tickets t ON t.id = c.ticket_id
            JOIN orders o ON o.id = t.order_id
            WHERE upper(c.session_code) = upper(:code) AND o.customer_id = :uid
            """
        ),
        {"code": code, "uid": user.id},
    ).mappings().fetchone()
    if row is None:
        log_event(
            logger,
            logging.WARNING,
            "CHECKIN_CODE_NOT_FOUND",
            f"Check-in code {code} not found for this customer",
        )
        raise AppError("CHECKIN_NOT_FOUND", "Check-in not found", 404)
    log_event(
        logger,
        logging.INFO,
        "CHECKIN_CODE_LOOKUP",
        f"Customer looked up check-in code {code}",
    )
    return {
        "id": str(row["id"]),
        "status": row["status"],
        "ticket_id": str(row["ticket_id"]),
        "expires_at": row["expires_at"].isoformat() if row["expires_at"] else None,
    }


class WebReplyBody(BaseModel):
    choice: str = Field(pattern="^[123]$")


@router.post("/{checkin_id}/reply")
def web_reply(
    checkin_id: UUID,
    body: WebReplyBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    row = db.execute(
        text(
            """
            SELECT c.session_code FROM checkins c
            JOIN tickets t ON t.id = c.ticket_id
            JOIN orders o ON o.id = t.order_id
            WHERE c.id = :id AND o.customer_id = :uid
            """
        ),
        {"id": checkin_id, "uid": user.id},
    ).fetchone()
    if row is None:
        raise AppError("CHECKIN_NOT_FOUND", "Check-in not found", 404)
    pid = f"web:{checkin_id}:{body.choice}"
    result = process_inbound_reply(
        db,
        channel="web",
        from_phone=None,
        text_body=f"{body.choice} {row.session_code}",
        provider_message_id=pid,
    )
    db.commit()
    return result
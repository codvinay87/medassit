from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_db
from app.shared.errors import AppError
from app.shared.internal_auth import verify_internal_token

router = APIRouter(prefix="/internal", tags=["internal"])


@router.get("/checkins/{checkin_id}")
def get_checkin_for_n8n(
    checkin_id: UUID,
    db: Session = Depends(get_db),
    _auth=Depends(verify_internal_token),
):
    row = db.execute(
        text(
            """
            SELECT c.id, c.session_code, c.status, c.scheduled_for, t.ticket_no
            FROM checkins c
            JOIN tickets t ON t.id = c.ticket_id
            WHERE c.id = :id
            """
        ),
        {"id": checkin_id},
    ).mappings().fetchone()
    if row is None:
        raise AppError("CHECKIN_NOT_FOUND", "Check-in not found", 404)
    return {
        "id": str(row["id"]),
        "session_code": row["session_code"],
        "status": row["status"],
        "scheduled_for": row["scheduled_for"].isoformat(),
        "ticket_no": row["ticket_no"],
    }
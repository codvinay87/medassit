from __future__ import annotations

import secrets
import string
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings

settings = get_settings()
_CODE_ALPHABET = string.ascii_uppercase + string.digits


def generate_session_code() -> str:
    suffix = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(4))
    return f"MA-{suffix}"


def schedule_checkin(
    db: Session,
    *,
    ticket_id: UUID,
    wait_minutes: int | None = None,
) -> tuple[UUID, str, datetime]:
    wait = wait_minutes if wait_minutes is not None else settings.checkin_wait_minutes
    scheduled = datetime.now(UTC) + timedelta(minutes=wait)
    last_err: Exception | None = None
    for _ in range(8):
        code = generate_session_code()
        try:
            with db.begin_nested():
                checkin_id = db.execute(
                    text(
                        """
                        INSERT INTO checkins (ticket_id, session_code, status, scheduled_for)
                        VALUES (:tid, :code, 'SCHEDULED', :sched)
                        RETURNING id
                        """
                    ),
                    {"tid": ticket_id, "code": code, "sched": scheduled},
                ).scalar_one()
            return checkin_id, code, scheduled
        except IntegrityError as exc:
            last_err = exc
            continue
    raise RuntimeError("could not allocate unique session_code") from last_err
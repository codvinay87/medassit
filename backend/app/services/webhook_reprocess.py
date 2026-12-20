from __future__ import annotations

import json
import logging
from typing import Any
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services import order_webhook as ow
from app.shared.errors import AppError

logger = logging.getLogger("medassist")


def reprocess_sync_log(db: Session, sync_log_id: int) -> dict[str, Any]:
    log_row = db.execute(
        text(
            """
            SELECT id, source, workflow, webhook_event_id, message
            FROM sync_logs
            WHERE id = :id
            """
        ),
        {"id": sync_log_id},
    ).mappings().fetchone()
    if log_row is None:
        raise AppError("SYNC_LOG_NOT_FOUND", "Sync log row not found", 404)

    wh_pk = log_row["webhook_event_id"]
    if wh_pk is None:
        raise AppError("REPROCESS_NOT_SUPPORTED", "This sync log cannot be reprocessed", 409)

    wh = db.execute(
        text(
            """
            SELECT id, event_id, event_type, payload, status
            FROM webhook_events
            WHERE id = :id
            FOR UPDATE
            """
        ),
        {"id": wh_pk},
    ).mappings().fetchone()
    if wh is None:
        raise AppError("WEBHOOK_EVENT_NOT_FOUND", "Linked webhook event not found", 404)
    if wh["status"] != "FAILED":
        raise AppError("ALREADY_PROCESSED", "Webhook event is not in FAILED state", 409)

    raw = wh["payload"]
    body = raw if isinstance(raw, dict) else json.loads(raw)
    event_id = wh["event_id"]
    try:
        if wh["event_type"] == "order.placed":
            ow.process_order_placed(db, body)
        elif wh["event_type"] == "order.delivered":
            ow.process_order_delivered(db, body)
        elif wh["event_type"] == "order.cancelled":
            ow.process_order_cancelled(db, body)
        else:
            raise AppError("REPROCESS_NOT_SUPPORTED", f"Unsupported event_type {wh['event_type']}", 409)
        ow.mark_webhook_processed(db, event_id)
        db.commit()
        return {"status": "reprocessed", "event_id": event_id}
    except AppError as exc:
        db.rollback()
        ow.mark_webhook_processed(db, event_id, failed=True, error=exc.code)
        db.commit()
        raise
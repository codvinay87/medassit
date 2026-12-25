from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.logging import log_event
from app.db import get_db
from app.services import order_webhook as ow
from app.shared.errors import AppError
from app.webhooks.signature import verify_hmac_sha256

router = APIRouter(prefix="/webhooks", tags=["webhooks"])
logger = logging.getLogger("medassist")
settings = get_settings()


@router.post("/orders")
async def orders_webhook(request: Request, db: Session = Depends(get_db)):
    raw = await request.body()
    sig = request.headers.get("X-Signature")
    if not verify_hmac_sha256(settings.order_webhook_secret, raw, sig):
        log_event(
            logger,
            logging.WARNING,
            "WEBHOOK_REJECTED",
            'Order event rejected: reason="bad signature" status=401',
            reason="bad signature",
            status=401,
        )
        raise AppError("WEBHOOK_REJECTED", "Invalid webhook signature", 401)

    try:
        body = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AppError("VALIDATION_ERROR", "Invalid JSON body", 422) from exc

    event_id = body.get("event_id")
    event_type = body.get("event_type")
    if not event_id or not event_type:
        raise AppError("VALIDATION_ERROR", "event_id and event_type required", 422)

    if not ow.record_webhook_received(
        db,
        source="orders_simulator",
        event_id=event_id,
        event_type=event_type,
        payload=body,
    ):
        log_event(
            logger,
            logging.WARNING,
            "WEBHOOK_DUPLICATE",
            f"Order event {event_id} already processed; ignored",
        )
        db.commit()
        return JSONResponse({"status": "accepted", "duplicate": True}, status_code=202)

    try:
        if event_type == "order.placed":
            ow.process_order_placed(db, body)
        elif event_type == "order.delivered":
            ow.process_order_delivered(db, body)
        elif event_type == "order.cancelled":
            ow.process_order_cancelled(db, body)
        else:
            raise AppError("VALIDATION_ERROR", f"Unknown event_type {event_type}", 422)
        ow.mark_webhook_processed(db, event_id)
        db.commit()
    except AppError as exc:
        ow.mark_webhook_processed(db, event_id, failed=True, error=exc.code)
        wh_pk = db.execute(
            text("SELECT id FROM webhook_events WHERE event_id = :eid"),
            {"eid": event_id},
        ).scalar_one()
        db.execute(
            text(
                """
                INSERT INTO sync_logs (source, level, message, workflow, webhook_event_id)
                VALUES ('outbox', 'ERROR', :msg, 'orders_webhook', :wh_id)
                """
            ),
            {"msg": exc.message, "wh_id": wh_pk},
        )
        db.commit()
        if exc.code == "ORDER_NOT_PLACED":
            log_event(
                logger,
                logging.WARNING,
                "WEBHOOK_REJECTED",
                f'Order event rejected: reason="delivered arrived before placed for {body.get("order", {}).get("external_order_id")}" status=409',
                status=409,
            )
        raise

    return JSONResponse({"status": "accepted", "duplicate": False}, status_code=202)
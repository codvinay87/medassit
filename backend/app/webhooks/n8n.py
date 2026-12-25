from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Body, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import log_event
from app.db import get_db
from app.services.checkin_channels import record_whatsapp_skipped_if_needed
from app.services.messages import insert_outbound_message, normalize_outbound_channel
from app.services.reply_processor import process_inbound_reply
from app.services.task_costs import record_outbound_message_cost, record_task_cost
from app.config import get_settings
from app.services.ticket_transitions import apply_transition
from app.shared.errors import AppError
from app.shared.internal_auth import verify_internal_token

router = APIRouter(prefix="/webhooks/n8n", tags=["webhooks-n8n"])
logger = logging.getLogger("medassist")


class N8nErrorBody(BaseModel):
    workflow: str = Field(min_length=1)
    node: str = Field(min_length=1)
    message: str = Field(min_length=1)
    execution_id: str = Field(min_length=1)
    execution_url: str | None = None


class CheckinSentBody(BaseModel):
    checkin_id: UUID
    results: list[dict]
    n8n_execution_id: str | None = None


@router.post("/checkin-sent")
def checkin_sent(
    body: CheckinSentBody,
    db: Session = Depends(get_db),
    _auth=Depends(verify_internal_token),
):
    row = db.execute(
        text(
            """
            SELECT c.id, c.ticket_id, c.status
            FROM checkins c
            WHERE c.id = :id
            """
        ),
        {"id": body.checkin_id},
    ).mappings().fetchone()
    if row is None:
        return {"status": "ignored"}
    already_sent = row["status"] == "SENT"
    if not already_sent:
        db.execute(
            text(
                """
                UPDATE checkins SET status = 'SENT', sent_at = now(), updated_at = now()
                WHERE id = :id
                """
            ),
            {"id": body.checkin_id},
        )
    ticket = db.execute(
        text("SELECT status FROM tickets WHERE id = :id"),
        {"id": row.ticket_id},
    ).scalar_one()
    ticket_no = db.execute(
        text("SELECT ticket_no FROM tickets WHERE id = :id"),
        {"id": row.ticket_id},
    ).scalar_one_or_none()
    if not already_sent and ticket == "OPEN":
        apply_transition(db, row.ticket_id, "checkin_sent", actor_type="n8n", reason="wf1")
    sent_channels: set[str] = set()
    settings = get_settings()
    for item in body.results:
        ch_raw = str(item.get("channel") or "")
        ch_norm = normalize_outbound_channel(ch_raw)
        if ch_norm == "whatsapp" and not settings.whatsapp_enabled:
            continue
        if str(item.get("status", "")).lower() in ("skipped", "failed"):
            continue
        pid = item.get("provider_message_id")
        if not pid:
            continue
        inserted = insert_outbound_message(
            db,
            ticket_id=row.ticket_id,
            checkin_id=body.checkin_id,
            channel=str(item.get("channel") or ""),
            provider_message_id=str(pid),
            body_preview=item,
        )
        if not inserted:
            continue
        sent_channels.add(ch_norm or ch_raw.lower())
        log_event(
            logger,
            logging.INFO,
            "CHECKIN_SENT",
            f"Check-in sent on {item.get('channel')} (attempt 1 of 3)",
            ticket_id=str(row.ticket_id),
        )
        record_outbound_message_cost(
            db,
            ticket_id=row.ticket_id,
            channel=str(item.get("channel") or ""),
            provider_message_id=str(pid),
            ticket_label=ticket_no,
        )
    record_whatsapp_skipped_if_needed(
        db,
        ticket_id=row.ticket_id,
        checkin_id=body.checkin_id,
        sent_channels=sent_channels,
    )
    if body.n8n_execution_id:
        seen = db.execute(
            text(
                """
                SELECT 1 FROM task_costs
                WHERE cost_type = 'n8n_execution' AND ref_id = :ref
                LIMIT 1
                """
            ),
            {"ref": body.n8n_execution_id},
        ).scalar_one_or_none()
        if not seen:
            record_task_cost(
                db,
                ticket_id=row.ticket_id,
                cost_type="n8n_execution",
                quantity=1,
                ref_id=body.n8n_execution_id,
                ticket_label=ticket_no,
            )
    db.commit()
    return {"status": "accepted"}


REPLY_CHANNELS = ("whatsapp", "telegram", "email", "web")


def _reject_reply(reason: str) -> AppError:
    log_event(
        logger,
        logging.WARNING,
        "N8N_REPLY_REJECTED",
        f"Reply from n8n rejected: {reason}",
    )
    return AppError("VALIDATION_ERROR", reason, 422)


def _validate_reply_body(body: Any) -> tuple[str, str, str]:
    if not isinstance(body, dict):
        raise _reject_reply("Request body must be a JSON object")
    channel = body.get("channel")
    if channel is None:
        raise _reject_reply("channel is missing")
    if not isinstance(channel, str) or channel not in REPLY_CHANNELS:
        raise _reject_reply(f"channel is invalid; allowed channels: {', '.join(REPLY_CHANNELS)}")
    text_body = body.get("text")
    if text_body is None:
        raise _reject_reply("text is missing")
    if not isinstance(text_body, str):
        raise _reject_reply("text must be a string")
    pmid = body.get("provider_message_id")
    if pmid is None:
        raise _reject_reply("provider_message_id is missing")
    if not isinstance(pmid, str) or not pmid.strip():
        raise _reject_reply("provider_message_id must be a non-empty string")
    return channel, text_body, pmid


@router.post("/reply")
def n8n_reply(
    body: Any = Body(default=None),
    db: Session = Depends(get_db),
    _auth=Depends(verify_internal_token),
):
    channel, text_body, provider_message_id = _validate_reply_body(body)
    from_phone = body.get("from")
    result = process_inbound_reply(
        db,
        channel=channel,
        from_phone=from_phone if isinstance(from_phone, str) else None,
        text_body=text_body,
        provider_message_id=provider_message_id,
    )
    db.commit()
    return result


@router.post("/error")
def n8n_error(
    body: N8nErrorBody,
    db: Session = Depends(get_db),
    _auth=Depends(verify_internal_token),
):
    log_event(
        logger,
        logging.ERROR,
        "N8N_WORKFLOW_FAILED",
        f"{body.workflow} failed at node {body.node}: {body.message[:200]}",
    )
    db.execute(
        text(
            """
            INSERT INTO sync_logs (source, level, workflow, node, message, execution_id)
            VALUES ('n8n', 'ERROR', :workflow, :node, :message, :execution_id)
            """
        ),
        {
            "workflow": body.workflow,
            "node": body.node,
            "message": body.message,
            "execution_id": body.execution_id,
        },
    )
    db.commit()
    log_event(
        logger,
        logging.INFO,
        "SYNC_LOG_WRITTEN",
        f"Failure saved to Sync logs (execution {body.execution_id})",
    )
    return JSONResponse({"status": "accepted"}, status_code=202)
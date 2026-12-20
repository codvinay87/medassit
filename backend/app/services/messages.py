"""Outbound message persistence (check-in dedupe on provider_message_id)."""

from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session


def normalize_outbound_channel(channel: str) -> str:
    ch = (channel or "").lower()
    if ch == "gmail":
        return "email"
    return ch


def insert_outbound_message(
    db: Session,
    *,
    ticket_id: UUID,
    checkin_id: UUID,
    channel: str,
    provider_message_id: str,
    body_preview: dict | None = None,
) -> bool:
    """Insert outbound row; return True only when a new provider_message_id was stored."""
    if not provider_message_id:
        return False
    ch = normalize_outbound_channel(channel)
    if ch not in ("whatsapp", "telegram", "email"):
        return False
    preview = json.dumps(body_preview or {"channel": channel})
    row = db.execute(
        text(
            """
            INSERT INTO messages (
              ticket_id, checkin_id, channel, direction, body_preview,
              provider_message_id, status
            ) VALUES (
              :tid, :cid, :ch, 'outbound', :body, :pid, 'sent'
            )
            ON CONFLICT (provider_message_id) DO NOTHING
            RETURNING id
            """
        ),
        {
            "tid": ticket_id,
            "cid": checkin_id,
            "ch": ch,
            "body": preview,
            "pid": provider_message_id,
        },
    ).fetchone()
    return row is not None
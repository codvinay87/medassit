"""Check-in multi-channel delivery (WhatsApp optional via WHATSAPP_ENABLED)."""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.core.logging import log_event

logger = logging.getLogger("medassist")


def enabled_channel_codes(settings: Settings | None = None) -> list[str]:
    s = settings or get_settings()
    channels = ["telegram", "email"]
    if s.whatsapp_enabled:
        channels.insert(0, "whatsapp")
    return channels


def attach_delivery_channels(payload: dict) -> dict:
    """Add channel flags for WF1 (WhatsApp branch gated on channels.whatsapp_enabled)."""
    s = get_settings()
    out = dict(payload)
    out["channels"] = {"whatsapp_enabled": s.whatsapp_enabled}
    return out


def insert_skipped_channel_message(
    db: Session,
    *,
    ticket_id: UUID,
    checkin_id: UUID,
    channel: str,
) -> bool:
    from app.services.messages import normalize_outbound_channel

    ch = normalize_outbound_channel(channel)
    if ch not in ("whatsapp", "telegram", "email"):
        return False
    provider_message_id = f"skipped:{ch}:{checkin_id}"
    row = db.execute(
        text(
            """
            INSERT INTO messages (
              ticket_id, checkin_id, channel, direction, body_preview,
              provider_message_id, status
            ) VALUES (
              :tid, :cid, :ch, 'outbound', :body, :pid, 'skipped'
            )
            ON CONFLICT (provider_message_id) DO NOTHING
            RETURNING id
            """
        ),
        {
            "tid": ticket_id,
            "cid": checkin_id,
            "ch": ch,
            "body": '{"reason":"channel_disabled"}',
            "pid": provider_message_id,
        },
    ).fetchone()
    return row is not None


def record_whatsapp_skipped_if_needed(
    db: Session,
    *,
    ticket_id: UUID,
    checkin_id: UUID,
    sent_channels: set[str],
) -> None:
    settings = get_settings()
    if settings.whatsapp_enabled:
        return
    insert_skipped_channel_message(
        db, ticket_id=ticket_id, checkin_id=checkin_id, channel="whatsapp"
    )
    if sent_channels & {"telegram", "email", "gmail"}:
        log_event(
            logger,
            logging.INFO,
            "CHECKIN_WHATSAPP_SKIPPED",
            "WhatsApp is disabled, check-in sent on Gmail and Telegram only",
            ticket_id=str(ticket_id),
        )
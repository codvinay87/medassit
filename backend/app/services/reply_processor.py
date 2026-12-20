from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import log_event
from app.domain.replies import UNMATCHED_REPLY_TEXT, parse_reply_text
from app.domain.ticket_state import ticket_event_for_choice
from app.services.ticket_transitions import apply_transition

logger = logging.getLogger("medassist")

ACTION_RESPONSES: dict[str, dict[str, Any]] = {
    "ALL_GOOD": {
        "action": "ALL_GOOD",
        "reply_text": "Glad to hear you are doing well. Take care.",
        "notify_oncall": False,
    },
    "TALK": {
        "action": "TALK",
        "reply_text": "A medical support agent will call you back shortly.",
        "notify_oncall": True,
    },
    "AMBULANCE": {
        "action": "AMBULANCE",
        "reply_text": "Help is being arranged. Keep your phone close. If it is an emergency call 112 now.",
        "notify_oncall": True,
    },
    "OTHER": {
        "action": "OTHER",
        "reply_text": "A medical support agent will call you back shortly.",
        "notify_oncall": True,
    },
    "UNMATCHED": {
        "action": "UNMATCHED",
        "reply_text": UNMATCHED_REPLY_TEXT,
        "notify_oncall": False,
    },
}


def _find_checkin_by_code(db: Session, code: str):
    return db.execute(
        text(
            """
            SELECT c.id, c.ticket_id, c.status, c.reply_choice, c.session_code,
                   t.ticket_no, t.status AS ticket_status
            FROM checkins c
            JOIN tickets t ON t.id = c.ticket_id
            WHERE c.session_code = :code
            """
        ),
        {"code": code},
    ).mappings().fetchone()


def _find_open_checkin_for_sender(db: Session, *, phone: str | None, telegram_chat_id: str | None):
    if phone:
        row = db.execute(
            text(
                """
                SELECT c.id, c.ticket_id, c.status, c.reply_choice, c.session_code, t.ticket_no, t.status AS ticket_status
                FROM checkins c
                JOIN tickets t ON t.id = c.ticket_id
                JOIN orders o ON o.id = t.order_id
                JOIN users u ON u.id = o.customer_id
                WHERE u.phone_e164 = :phone
                  AND c.status IN ('SENT', 'SCHEDULED')
                  AND t.status NOT IN ('CLOSED', 'CANCELLED')
                ORDER BY c.created_at DESC
                LIMIT 1
                """
            ),
            {"phone": phone},
        ).mappings().fetchone()
        if row:
            return row
    if telegram_chat_id:
        return db.execute(
            text(
                """
                SELECT c.id, c.ticket_id, c.status, c.reply_choice, c.session_code, t.ticket_no, t.status AS ticket_status
                FROM checkins c
                JOIN tickets t ON t.id = c.ticket_id
                JOIN orders o ON o.id = t.order_id
                JOIN users u ON u.id = o.customer_id
                WHERE u.telegram_chat_id = :tg
                  AND c.status IN ('SENT', 'SCHEDULED')
                  AND t.status NOT IN ('CLOSED', 'CANCELLED')
                ORDER BY c.created_at DESC
                LIMIT 1
                """
            ),
            {"tg": telegram_chat_id},
        ).mappings().fetchone()
    return None


def process_inbound_reply(
    db: Session,
    *,
    channel: str,
    from_phone: str | None,
    text_body: str,
    provider_message_id: str,
) -> dict[str, Any]:
    dup = db.execute(
        text(
            """
            SELECT body_preview FROM messages
            WHERE provider_message_id = :pid
            """
        ),
        {"pid": provider_message_id},
    ).scalar_one_or_none()
    if dup is not None:
        import json

        return json.loads(dup)

    parsed = parse_reply_text(text_body)
    checkin = None
    if parsed.session_code:
        checkin = _find_checkin_by_code(db, parsed.session_code)
    else:
        checkin = _find_open_checkin_for_sender(db, phone=from_phone, telegram_chat_id=None)

    if checkin is None or parsed.choice is None:
        result = {**ACTION_RESPONSES["UNMATCHED"], "ticket_no": None}
        _store_inbound_message(db, channel=channel, provider_message_id=provider_message_id, preview=result)
        return result

    if checkin.status == "REPLIED" and checkin.reply_choice:
        choice = checkin.reply_choice
        result = {**ACTION_RESPONSES[choice], "ticket_no": checkin.ticket_no}
        _store_inbound_message(db, channel=channel, provider_message_id=provider_message_id, preview=result)
        return result

    choice = parsed.choice
    log_event(
        logger,
        logging.INFO,
        "REPLY_RECEIVED",
        f'Reply "{text_body[:32]}" received on {channel} for code {checkin.session_code} (choice {choice})',
        ticket_id=str(checkin.ticket_id),
    )
    db.execute(
        text(
            """
            UPDATE checkins
            SET status = 'REPLIED', reply_choice = :choice, replied_at = now(), updated_at = now()
            WHERE id = :id
            """
        ),
        {"choice": choice, "id": checkin.id},
    )
    if checkin.ticket_status == "CHECKIN_SENT":
        ev = ticket_event_for_choice(choice)
        apply_transition(db, checkin.ticket_id, ev, actor_type="system", reason=f"reply:{choice}")
        if choice == "ALL_GOOD":
            apply_transition(db, checkin.ticket_id, "close", actor_type="system", reason="auto_close_all_good")
    result = {**ACTION_RESPONSES[choice], "ticket_no": checkin.ticket_no}
    _store_inbound_message(
        db,
        channel=channel,
        provider_message_id=provider_message_id,
        preview=result,
        ticket_id=checkin.ticket_id,
        checkin_id=checkin.id,
    )
    return result


def _store_inbound_message(
    db: Session,
    *,
    channel: str,
    provider_message_id: str,
    preview: dict,
    ticket_id: UUID | None = None,
    checkin_id: UUID | None = None,
) -> None:
    import json

    db.execute(
        text(
            """
            INSERT INTO messages (
              ticket_id, checkin_id, channel, direction, body_preview,
              provider_message_id, status
            ) VALUES (
              :tid, :cid, :ch, 'inbound', :body, :pid, 'received'
            )
            """
        ),
        {
            "tid": ticket_id,
            "cid": checkin_id,
            "ch": channel,
            "body": json.dumps(preview),
            "pid": provider_message_id,
        },
    )
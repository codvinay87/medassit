from __future__ import annotations

import json
import logging
from typing import Any
from uuid import UUID

import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.logging import log_event

logger = logging.getLogger("medassist")

TOPIC_URLS = {
    "checkin.start": "/webhook/checkin-start",
    "ticket.status": "/webhook/ticket-status",
}

# R-144: 5 s, 30 s, 2 min, 10 min
BACKOFF_SECONDS = (5, 30, 120, 600)
HTTP_TIMEOUT_SECONDS = 5.0


def enqueue_outbox(db: Session, topic: str, payload: dict[str, Any]) -> UUID:
    row = db.execute(
        text(
            """
            INSERT INTO outbox (topic, payload)
            VALUES (:topic, CAST(:payload AS jsonb))
            RETURNING id
            """
        ),
        {"topic": topic, "payload": json.dumps(payload)},
    ).scalar_one()
    return row


def claim_pending_outbox(db: Session, *, limit: int = 10) -> list[dict[str, Any]]:
    rows = db.execute(
        text(
            """
            SELECT id, topic, payload, attempts
            FROM outbox
            WHERE sent_at IS NULL AND next_attempt_at <= now()
            ORDER BY created_at
            LIMIT :lim
            FOR UPDATE SKIP LOCKED
            """
        ),
        {"lim": limit},
    ).mappings().all()
    return [dict(r) for r in rows]


def deliver_to_n8n(topic: str, payload: dict[str, Any]) -> None:
    settings = get_settings()
    path = TOPIC_URLS.get(topic)
    if not path:
        raise ValueError(f"unknown outbox topic {topic}")
    url = f"{settings.n8n_base_url.rstrip('/')}{path}"
    with httpx.Client(timeout=HTTP_TIMEOUT_SECONDS) as client:
        resp = client.post(
            url,
            json=payload,
            headers={"X-Webhook-Token": settings.n8n_inbound_token},
        )
        resp.raise_for_status()


def mark_outbox_sent(db: Session, outbox_id: UUID) -> None:
    db.execute(
        text("UPDATE outbox SET sent_at = now(), updated_at = now() WHERE id = :id"),
        {"id": outbox_id},
    )


def mark_outbox_failed(db: Session, outbox_id: UUID, attempts: int, error: str) -> None:
    idx = min(attempts - 1, len(BACKOFF_SECONDS) - 1)
    backoff_sec = BACKOFF_SECONDS[max(0, idx)]
    db.execute(
        text(
            """
            UPDATE outbox
            SET attempts = :a, last_error = :err,
                next_attempt_at = now() + (:backoff || ' seconds')::interval,
                updated_at = now()
            WHERE id = :id
            """
        ),
        {"id": outbox_id, "a": attempts, "err": error[:500], "backoff": backoff_sec},
    )
    log_event(
        logger,
        logging.WARNING,
        "OUTBOX_SEND_FAILED",
        f"Outbox {outbox_id} failed attempt {attempts}: {error}",
    )


def process_pending_outbox(db: Session | None = None, *, limit: int = 10) -> int:
    """Claim rows, commit, POST n8n outside any DB transaction, then mark sent/failed."""
    from app.db import SessionLocal

    own_session = db is None
    if own_session:
        db = SessionLocal()
    sent = 0
    try:
        rows = claim_pending_outbox(db, limit=limit)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        if own_session:
            db.close()

    for row in rows:
        oid = row["id"]
        topic = row["topic"]
        payload = row["payload"] if isinstance(row["payload"], dict) else json.loads(row["payload"])
        attempts = int(row["attempts"]) + 1
        try:
            deliver_to_n8n(topic, payload)
        except Exception as exc:
            mark_db = SessionLocal()
            try:
                mark_outbox_failed(mark_db, oid, attempts, str(exc))
                mark_db.commit()
            finally:
                mark_db.close()
            continue
        mark_db = SessionLocal()
        try:
            mark_outbox_sent(mark_db, oid)
            mark_db.commit()
            sent += 1
        finally:
            mark_db.close()
    return sent
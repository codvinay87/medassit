from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import text

from app.config import get_settings
from app.core.logging import log_event
from app.db import SessionLocal
from app.services.checkin_channels import enabled_channel_codes
from app.services.ticket_transitions import apply_transition
from app.services.outbox import process_pending_outbox
from app.jobs.scheduler_env import assert_no_skip_lock_outside_pytest, escalation_lock_bypassed

logger = logging.getLogger("medassist")
settings = get_settings()
_scheduler: BackgroundScheduler | None = None
_NO_REPLY_LOCK_KEY = 41_4242


def _no_reply_escalation() -> None:
    db = SessionLocal()
    try:
        if escalation_lock_bypassed():
            got_lock = True
        else:
            # Transaction-level lock: released on commit/rollback of this same
            # connection, so a pooled idle session cannot keep key 414242.
            got_lock = bool(
                db.execute(
                    text("SELECT pg_try_advisory_xact_lock(:k)"),
                    {"k": _NO_REPLY_LOCK_KEY},
                ).scalar_one()
            )
        if not got_lock:
            db.rollback()
            return
        enabled = enabled_channel_codes(settings)
        rows = db.execute(
            text(
                """
                SELECT c.id, c.ticket_id
                FROM checkins c
                JOIN tickets t ON t.id = c.ticket_id
                WHERE c.status = 'SENT'
                  AND c.replied_at IS NULL
                  AND c.sent_at < now() - (:mins || ' minutes')::interval
                  AND t.status = 'CHECKIN_SENT'
                  AND EXISTS (
                    SELECT 1 FROM messages m
                    WHERE m.checkin_id = c.id
                      AND m.direction = 'outbound'
                      AND m.status IN ('sent', 'delivered', 'read')
                      AND m.channel = ANY(:enabled)
                  )
                  AND NOT EXISTS (
                    SELECT 1 FROM messages m
                    WHERE m.checkin_id = c.id
                      AND m.direction = 'outbound'
                      AND m.status = 'failed'
                      AND m.channel = ANY(:enabled)
                  )
                """
            ),
            {"mins": settings.no_reply_timeout_minutes, "enabled": enabled},
        ).mappings().all()
        if rows:
            log_event(
                logger,
                logging.INFO,
                "NO_REPLY_CHECK",
                f"Scheduler checked {len(rows)} check-ins waiting for a reply",
            )
        for row in rows:
            log_event(
                logger,
                logging.WARNING,
                "NO_REPLY_TIMEOUT",
                f"No reply for ticket {row.ticket_id} after {settings.no_reply_timeout_minutes} minutes",
                ticket_id=str(row.ticket_id),
            )
            db.execute(
                text("UPDATE checkins SET status = 'TIMED_OUT', updated_at = now() WHERE id = :id"),
                {"id": row["id"]},
            )
            apply_transition(
                db,
                row.ticket_id,
                "no_reply_timeout",
                actor_type="scheduler",
                reason="no_reply",
            )
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _outbox_worker() -> None:
    process_pending_outbox()


def schedule_ambulance_arrival(request_id: UUID, delay_seconds: int) -> None:
    """Simulate ambulance arrival after EN_ROUTE (PLAN AMBULANCE_ARRIVAL_SIM_SECONDS)."""
    from threading import Timer

    from app.services.ambulance import mark_ambulance_arrived

    if _scheduler is None:
        Timer(delay_seconds, mark_ambulance_arrived, args=[request_id]).start()
        return
    run_at = datetime.now(ZoneInfo("Asia/Kolkata")) + timedelta(seconds=delay_seconds)
    _scheduler.add_job(
        mark_ambulance_arrived,
        trigger="date",
        run_date=run_at,
        args=[request_id],
        id=f"ambulance_arrival_{request_id}",
        replace_existing=True,
    )


def start_scheduler() -> None:
    global _scheduler
    assert_no_skip_lock_outside_pytest()
    if os.environ.get("DISABLE_SCHEDULER") == "1":
        return
    if _scheduler is not None:
        return
    _scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
    _scheduler.add_job(_no_reply_escalation, "interval", minutes=5, id="no_reply")
    _scheduler.add_job(_outbox_worker, "interval", seconds=30, id="outbox")
    _scheduler.start()


def shutdown_scheduler() -> None:
    global _scheduler
    if _scheduler:
        _scheduler.shutdown(wait=False)
        _scheduler = None
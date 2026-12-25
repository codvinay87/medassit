"""Advisory lock: only one no-reply escalation run owns the scheduler lock."""

from __future__ import annotations

import os
import threading
import uuid

import pytest
from sqlalchemy import create_engine, text

from app.jobs.scheduler_env import assert_no_skip_lock_outside_pytest


def test_skip_lock_rejected_outside_pytest(monkeypatch):
    monkeypatch.setenv("NO_REPLY_ESCALATION_SKIP_LOCK", "1")
    import sys

    pytest_mod = sys.modules.pop("pytest", None)
    try:
        with pytest.raises(RuntimeError, match="not a pytest run"):
            assert_no_skip_lock_outside_pytest()
    finally:
        if pytest_mod is not None:
            sys.modules["pytest"] = pytest_mod


@pytest.mark.integration
def test_concurrent_no_reply_escalation_escalates_once(db_session, monkeypatch):
    import app.jobs.scheduler as sched

    monkeypatch.setattr(sched.settings, "whatsapp_enabled", False)
    monkeypatch.setattr(sched.settings, "no_reply_timeout_minutes", 60)

    order_id = db_session.execute(
        text(
            """
            INSERT INTO orders (
              external_order_id, customer_id, store_id, address_id,
              status, has_life_saving, alert_status, placed_at
            )
            SELECT
              :ext, u.id, s.id, a.id,
              'delivered', true, 'CALL_NOW', now()
            FROM users u
            JOIN addresses a ON a.user_id = u.id
            CROSS JOIN stores s
            WHERE u.email = 'customer1@no-email.invalid' AND s.code = 'DS-SAKET-01'
            LIMIT 1
            RETURNING id
            """
        ),
        {"ext": f"BLK-LOCK-{uuid.uuid4().hex[:8]}"},
    ).scalar_one()
    call_id = db_session.execute(
        text("INSERT INTO calls (order_id, status) VALUES (:oid, 'PENDING') RETURNING id"),
        {"oid": order_id},
    ).scalar_one()
    ticket_id = db_session.execute(
        text(
            """
            INSERT INTO tickets (ticket_no, order_id, call_id, type, status, source, opened_at)
            VALUES (:no, :oid, :cid, 'CHECKIN', 'CHECKIN_SENT', 'dashboard', now())
            RETURNING id
            """
        ),
        {
            "no": f"TKT-{uuid.uuid4().int % 1_000_000:06d}",
            "oid": order_id,
            "cid": call_id,
        },
    ).scalar_one()
    checkin_id = db_session.execute(
        text(
            """
            INSERT INTO checkins (ticket_id, session_code, status, scheduled_for, sent_at)
            VALUES (:tid, :code, 'SENT', now(), now() - interval '2 hours')
            RETURNING id
            """
        ),
        {"tid": ticket_id, "code": f"MA-{uuid.uuid4().hex[:4].upper()}"},
    ).scalar_one()
    db_session.execute(
        text(
            """
            INSERT INTO messages (ticket_id, checkin_id, channel, direction, body_preview, provider_message_id, status)
            VALUES
              (:tid, :cid, 'telegram', 'outbound', '{}', :p1, 'sent'),
              (:tid, :cid, 'email', 'outbound', '{}', :p2, 'sent')
            """
        ),
        {
            "tid": ticket_id,
            "cid": checkin_id,
            "p1": f"tg-lock-{checkin_id}",
            "p2": f"em-lock-{checkin_id}",
        },
    )
    db_session.commit()

    from app.jobs.scheduler import _no_reply_escalation

    barrier = threading.Barrier(2)
    errors: list[BaseException] = []

    def run_once() -> None:
        try:
            barrier.wait(timeout=5)
            _no_reply_escalation()
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    t1 = threading.Thread(target=run_once)
    t2 = threading.Thread(target=run_once)
    t1.start()
    t2.start()
    t1.join(timeout=10)
    t2.join(timeout=10)
    assert not errors

    db_url = os.environ["DATABASE_URL"]
    engine = create_engine(db_url)
    try:
        with engine.connect() as conn:
            ev_count = conn.execute(
                text(
                    """
                    SELECT count(*) FROM ticket_events
                    WHERE ticket_id = :tid AND reason = 'no_reply'
                    """
                ),
                {"tid": ticket_id},
            ).scalar_one()
            status = conn.execute(
                text("SELECT status FROM tickets WHERE id = :id"),
                {"id": ticket_id},
            ).scalar_one()
        assert ev_count == 1
        assert status == "NEEDS_CALLBACK"
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM messages WHERE checkin_id = :cid"), {"cid": checkin_id})
            conn.execute(text("DELETE FROM checkins WHERE id = :cid"), {"cid": checkin_id})
            conn.execute(text("DELETE FROM ticket_events WHERE ticket_id = :tid"), {"tid": ticket_id})
            conn.execute(text("DELETE FROM tickets WHERE id = :tid"), {"tid": ticket_id})
            conn.execute(text("DELETE FROM calls WHERE id = :cid"), {"cid": call_id})
            conn.execute(text("DELETE FROM orders WHERE id = :oid"), {"oid": order_id})
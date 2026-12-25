"""MA-004: no-reply escalation must release advisory lock 414242 after each run."""

from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import create_engine, text

_LOCK_KEY = 41_4242

_HELD_LOCK_SQL = """
SELECT l.pid, a.state, l.classid, l.objid, l.granted
FROM pg_locks l
JOIN pg_stat_activity a ON a.pid = l.pid
WHERE l.locktype = 'advisory'
  AND a.datname = current_database()
  AND ((l.classid::bigint << 32) | (l.objid::bigint)) = :k
"""


def _held_advisory_locks(engine) -> list:
    with engine.connect() as conn:
        return list(conn.execute(text(_HELD_LOCK_SQL), {"k": _LOCK_KEY}).mappings().all())


def _insert_stale_checkin(db_session):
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
        {"ext": f"BLK-MA004-{uuid.uuid4().hex[:8]}"},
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
            "p1": f"tg-ma004-{checkin_id}",
            "p2": f"em-ma004-{checkin_id}",
        },
    )
    db_session.commit()
    return order_id, call_id, ticket_id, checkin_id


def _cleanup(engine, *, order_id, call_id, ticket_id, checkin_id) -> None:
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM messages WHERE checkin_id = :cid"), {"cid": checkin_id})
        conn.execute(text("DELETE FROM checkins WHERE id = :cid"), {"cid": checkin_id})
        conn.execute(text("DELETE FROM ticket_events WHERE ticket_id = :tid"), {"tid": ticket_id})
        conn.execute(text("DELETE FROM task_costs WHERE ticket_id = :tid"), {"tid": ticket_id})
        conn.execute(
            text(
                """
                DELETE FROM outbox
                WHERE topic = 'ticket.status'
                  AND payload->>'ticket_no' = (SELECT ticket_no FROM tickets WHERE id = :tid)
                """
            ),
            {"tid": ticket_id},
        )
        conn.execute(text("DELETE FROM tickets WHERE id = :tid"), {"tid": ticket_id})
        conn.execute(text("DELETE FROM calls WHERE id = :cid"), {"cid": call_id})
        conn.execute(text("DELETE FROM orders WHERE id = :oid"), {"oid": order_id})


@pytest.mark.integration
def test_ma_004_advisory_lock_released_after_run(monkeypatch):
    """AC-1: after a lock-enabled run, no session still holds advisory key 414242."""
    monkeypatch.delenv("NO_REPLY_ESCALATION_SKIP_LOCK", raising=False)
    import app.jobs.scheduler as sched

    monkeypatch.setattr(sched.settings, "whatsapp_enabled", False)
    monkeypatch.setattr(sched.settings, "no_reply_timeout_minutes", 60)
    from app.jobs.scheduler import _no_reply_escalation

    _no_reply_escalation()

    engine = create_engine(os.environ["DATABASE_URL"])
    try:
        held = _held_advisory_locks(engine)
        assert held == [], f"advisory lock 414242 still held: {held}"
    finally:
        engine.dispose()


@pytest.mark.integration
def test_ma_004_no_reply_runs_repeatedly(db_session, monkeypatch):
    """AC-2: a later run on the same pool still escalates a stale SENT check-in."""
    monkeypatch.delenv("NO_REPLY_ESCALATION_SKIP_LOCK", raising=False)
    import app.jobs.scheduler as sched

    monkeypatch.setattr(sched.settings, "whatsapp_enabled", False)
    monkeypatch.setattr(sched.settings, "no_reply_timeout_minutes", 60)
    from app.jobs.scheduler import _no_reply_escalation

    db_url = os.environ["DATABASE_URL"]
    engine = create_engine(db_url)
    order_id = call_id = ticket_id = checkin_id = None
    try:
        # First run (lock enabled) must not leave the lock stuck on the pool.
        _no_reply_escalation()
        assert _held_advisory_locks(engine) == []

        order_id, call_id, ticket_id, checkin_id = _insert_stale_checkin(db_session)

        # Second run on the same engine/pool must still escalate.
        _no_reply_escalation()

        with engine.connect() as conn:
            checkin_st = conn.execute(
                text("SELECT status FROM checkins WHERE id = :id"),
                {"id": checkin_id},
            ).scalar_one()
            ticket_st = conn.execute(
                text("SELECT status FROM tickets WHERE id = :id"),
                {"id": ticket_id},
            ).scalar_one()
        assert checkin_st == "TIMED_OUT"
        assert ticket_st == "NEEDS_CALLBACK"
        assert _held_advisory_locks(engine) == []
    finally:
        if checkin_id is not None:
            _cleanup(
                engine,
                order_id=order_id,
                call_id=call_id,
                ticket_id=ticket_id,
                checkin_id=checkin_id,
            )
        engine.dispose()

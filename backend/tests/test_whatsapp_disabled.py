"""WhatsApp off switch (WHATSAPP_ENABLED=false)."""

from __future__ import annotations

import logging
import os
import uuid

import pytest
from sqlalchemy import create_engine, text


@pytest.fixture
def whatsapp_off(monkeypatch):
    monkeypatch.setenv("WHATSAPP_ENABLED", "false")
    from app.config import get_settings

    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _delete_wa_fixture(db_url: str, *, order_id, call_id, ticket_id, checkin_id) -> None:
    engine = create_engine(db_url)
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM messages WHERE checkin_id = :cid"), {"cid": checkin_id})
        conn.execute(text("DELETE FROM checkins WHERE id = :cid"), {"cid": checkin_id})
        conn.execute(text("DELETE FROM ticket_events WHERE ticket_id = :tid"), {"tid": ticket_id})
        conn.execute(text("DELETE FROM task_costs WHERE ticket_id = :tid"), {"tid": ticket_id})
        conn.execute(text("DELETE FROM tickets WHERE id = :tid"), {"tid": ticket_id})
        conn.execute(text("DELETE FROM calls WHERE id = :cid"), {"cid": call_id})
        conn.execute(text("DELETE FROM orders WHERE id = :oid"), {"oid": order_id})


def _insert_wa_fixture(db_session):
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
        {"ext": f"BLK-WA-OFF-{uuid.uuid4().hex[:8]}"},
    ).scalar_one()
    call_id = db_session.execute(
        text("INSERT INTO calls (order_id, status) VALUES (:oid, 'PENDING') RETURNING id"),
        {"oid": order_id},
    ).scalar_one()
    ticket_id = db_session.execute(
        text(
            """
            INSERT INTO tickets (ticket_no, order_id, call_id, type, status, source, opened_at)
            VALUES (:no, :oid, :cid, 'CHECKIN', 'OPEN', 'dashboard', now())
            RETURNING id
            """
        ),
        {
            "no": f"TKT-WA-{uuid.uuid4().hex[:6].upper()}",
            "oid": order_id,
            "cid": call_id,
        },
    ).scalar_one()
    checkin_id = db_session.execute(
        text(
            """
            INSERT INTO checkins (ticket_id, session_code, status, scheduled_for)
            VALUES (:tid, :code, 'SCHEDULED', now() + interval '30 minutes')
            RETURNING id
            """
        ),
        {"tid": ticket_id, "code": f"MA-{uuid.uuid4().hex[:4].upper()}"},
    ).scalar_one()
    db_session.commit()
    return order_id, call_id, ticket_id, checkin_id


@pytest.mark.integration
def test_checkin_without_whatsapp_skips_channel_and_does_not_escalate(
    client, db_session, whatsapp_off, caplog, monkeypatch
):
    order_id, call_id, ticket_id, checkin_id = _insert_wa_fixture(db_session)
    db_url = os.environ["DATABASE_URL"]
    try:
        token = os.environ.get("INTERNAL_TOKEN", "local-dev-internal-token-change-me")
        body = {
            "checkin_id": str(checkin_id),
            "results": [
                {"channel": "telegram", "status": "sent", "provider_message_id": f"t-{checkin_id}"},
                {"channel": "gmail", "status": "sent", "provider_message_id": f"g-{checkin_id}"},
                {
                    "channel": "whatsapp",
                    "status": "failed",
                    "provider_message_id": f"w-{checkin_id}",
                },
            ],
            "n8n_execution_id": f"exec-{checkin_id}",
        }
        with caplog.at_level(logging.INFO):
            res = client.post(
                "/webhooks/n8n/checkin-sent",
                json=body,
                headers={"X-Internal-Token": token},
            )
        assert res.status_code == 200

        engine = create_engine(db_url)
        with engine.connect() as conn:
            status = conn.execute(
                text("SELECT status FROM tickets WHERE id = :id"),
                {"id": ticket_id},
            ).scalar_one()
            assert status == "CHECKIN_SENT"
            skipped = conn.execute(
                text(
                    """
                    SELECT 1 FROM messages
                    WHERE checkin_id = :cid AND channel = 'whatsapp' AND status = 'skipped'
                    """
                ),
                {"cid": checkin_id},
            ).scalar_one_or_none()
            wa_cost = conn.execute(
                text(
                    """
                    SELECT 1 FROM task_costs
                    WHERE ticket_id = :tid AND cost_type = 'whatsapp_message'
                    """
                ),
                {"tid": ticket_id},
            ).scalar_one_or_none()
            sent = conn.execute(
                text(
                    """
                    SELECT count(*) FROM messages
                    WHERE checkin_id = :cid AND status = 'sent'
                    """
                ),
                {"cid": checkin_id},
            ).scalar_one()
        assert skipped is not None
        assert wa_cost is None
        assert sent == 2
        assert any(
            "WhatsApp is disabled, check-in sent on Gmail and Telegram only" in r.message
            for r in caplog.records
        )
        assert not any("WF-ERR" in r.message for r in caplog.records)

        with engine.connect() as conn:
            conn.execute(
                text(
                    """
                    UPDATE checkins
                    SET status = 'SENT', sent_at = now() - interval '5 minutes'
                    WHERE id = :cid
                    """
                ),
                {"cid": checkin_id},
            )
            conn.commit()

        monkeypatch.setenv("NO_REPLY_TIMEOUT_MINUTES", "30")
        from app.config import get_settings

        get_settings.cache_clear()
        import app.jobs.scheduler as sched

        monkeypatch.setattr(sched.settings, "whatsapp_enabled", False)
        monkeypatch.setattr(sched.settings, "no_reply_timeout_minutes", 30)
        from app.jobs.scheduler import _no_reply_escalation

        with caplog.at_level(logging.WARNING):
            _no_reply_escalation()
        get_settings.cache_clear()
        with engine.connect() as conn:
            status_after = conn.execute(
                text("SELECT status FROM tickets WHERE id = :id"),
                {"id": ticket_id},
            ).scalar_one()
        assert status_after == "CHECKIN_SENT"
    finally:
        _delete_wa_fixture(db_url, order_id=order_id, call_id=call_id, ticket_id=ticket_id, checkin_id=checkin_id)


@pytest.mark.integration
def test_no_reply_on_all_channels_escalates_to_needs_callback(
    client, db_session, whatsapp_off, caplog, monkeypatch
):
    """All enabled channels delivered; no customer reply → scheduler NEEDS_CALLBACK."""
    order_id, call_id, ticket_id, checkin_id = _insert_wa_fixture(db_session)
    db_url = os.environ["DATABASE_URL"]
    try:
        token = os.environ.get("INTERNAL_TOKEN", "local-dev-internal-token-change-me")
        body = {
            "checkin_id": str(checkin_id),
            "results": [
                {"channel": "telegram", "status": "sent", "provider_message_id": f"t2-{checkin_id}"},
                {"channel": "gmail", "status": "sent", "provider_message_id": f"g2-{checkin_id}"},
            ],
            "n8n_execution_id": f"exec2-{checkin_id}",
        }
        res = client.post(
            "/webhooks/n8n/checkin-sent",
            json=body,
            headers={"X-Internal-Token": token},
        )
        assert res.status_code == 200

        engine = create_engine(db_url)
        with engine.connect() as conn:
            conn.execute(
                text(
                    """
                    UPDATE tickets SET status = 'CHECKIN_SENT' WHERE id = :tid
                    """
                ),
                {"tid": ticket_id},
            )
            conn.execute(
                text(
                    """
                    UPDATE checkins
                    SET status = 'SENT', sent_at = now() - interval '2 hours'
                    WHERE id = :cid
                    """
                ),
                {"cid": checkin_id},
            )
            conn.commit()

        monkeypatch.setenv("NO_REPLY_TIMEOUT_MINUTES", "60")
        from app.config import get_settings

        get_settings.cache_clear()
        import app.jobs.scheduler as sched

        monkeypatch.setattr(sched.settings, "whatsapp_enabled", False)
        monkeypatch.setattr(sched.settings, "no_reply_timeout_minutes", 60)
        from app.jobs.scheduler import _no_reply_escalation

        with caplog.at_level(logging.WARNING):
            _no_reply_escalation()
        get_settings.cache_clear()

        with engine.connect() as conn:
            status_after = conn.execute(
                text("SELECT status FROM tickets WHERE id = :id"),
                {"id": ticket_id},
            ).scalar_one()
            checkin_st = conn.execute(
                text("SELECT status FROM checkins WHERE id = :id"),
                {"id": checkin_id},
            ).scalar_one()
        assert status_after == "NEEDS_CALLBACK", status_after
        assert checkin_st == "TIMED_OUT"
        assert any(getattr(r, "event", "") == "NO_REPLY_TIMEOUT" for r in caplog.records)
    finally:
        _delete_wa_fixture(db_url, order_id=order_id, call_id=call_id, ticket_id=ticket_id, checkin_id=checkin_id)
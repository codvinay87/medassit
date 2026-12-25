"""MA-005: ticket detail symptoms payload and check-in resend."""

from __future__ import annotations

import logging
import os
import re
import uuid

import pytest
from sqlalchemy import create_engine, text

SESSION_CODE_RE = re.compile(r"^MA-[A-Z0-9]{4}$")
SYMPTOM_TEXT = "feeling dizzy and sweating"


def _login(client, email: str) -> str:
    res = client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": os.environ.get("DEMO_SEED_PASSWORD", "demo-password"),
        },
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def _insert_delivered_order(db_session):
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
        {"ext": f"BLK-MA005-{uuid.uuid4().hex[:8]}"},
    ).scalar_one()
    call_id = db_session.execute(
        text("INSERT INTO calls (order_id, status) VALUES (:oid, 'PENDING') RETURNING id"),
        {"oid": order_id},
    ).scalar_one()
    db_session.commit()
    return order_id, call_id


def _build_needs_callback_ticket(client, db_session, support_token: str):
    """API + webhooks recipe from MA-005 story."""
    order_id, call_id = _insert_delivered_order(db_session)
    headers = {"Authorization": f"Bearer {support_token}"}

    start = client.post(f"/api/v1/calls/{call_id}/start", headers=headers)
    assert start.status_code == 200, start.text
    ticket_id = uuid.UUID(start.json()["ticket_id"])

    sym = client.post(
        f"/api/v1/tickets/{ticket_id}/symptoms",
        headers=headers,
        json={"text": SYMPTOM_TEXT, "severity": "moderate"},
    )
    assert sym.status_code == 200, sym.text

    done = client.post(
        f"/api/v1/calls/{call_id}/complete",
        headers=headers,
        json={"outcome": "reached_ok"},
    )
    assert done.status_code == 200, done.text
    checkin_id = done.json()["checkin_id"]
    session_code = done.json()["session_code"]

    token = os.environ.get("INTERNAL_TOKEN", "local-dev-internal-token-change-me")
    wh_headers = {"X-Internal-Token": token}

    sent = client.post(
        "/webhooks/n8n/checkin-sent",
        headers=wh_headers,
        json={
            "checkin_id": checkin_id,
            "results": [
                {
                    "channel": "telegram",
                    "status": "sent",
                    "provider_message_id": f"e2e-{uuid.uuid4()}",
                }
            ],
        },
    )
    assert sent.status_code == 200, sent.text

    reply = client.post(
        "/webhooks/n8n/reply",
        headers=wh_headers,
        json={
            "channel": "telegram",
            "text": f"2 {session_code}",
            "provider_message_id": f"e2e-{uuid.uuid4()}",
        },
    )
    assert reply.status_code == 200, reply.text

    return order_id, call_id, ticket_id, uuid.UUID(checkin_id)


def _cleanup(engine, *, order_id, call_id, ticket_id) -> None:
    with engine.begin() as conn:
        conn.execute(
            text("DELETE FROM symptom_logs WHERE ticket_id = :tid"),
            {"tid": ticket_id},
        )
        conn.execute(text("DELETE FROM messages WHERE ticket_id = :tid"), {"tid": ticket_id})
        conn.execute(text("DELETE FROM outbox WHERE payload->>'ticket_id' = :tid"), {"tid": str(ticket_id)})
        conn.execute(text("DELETE FROM checkins WHERE ticket_id = :tid"), {"tid": ticket_id})
        conn.execute(text("DELETE FROM ticket_events WHERE ticket_id = :tid"), {"tid": ticket_id})
        conn.execute(text("DELETE FROM task_costs WHERE ticket_id = :tid"), {"tid": ticket_id})
        conn.execute(text("DELETE FROM tickets WHERE id = :tid"), {"tid": ticket_id})
        conn.execute(text("DELETE FROM calls WHERE id = :cid"), {"cid": call_id})
        conn.execute(text("DELETE FROM orders WHERE id = :oid"), {"oid": order_id})


def _insert_closed_ticket(db_session):
    order_id, call_id = _insert_delivered_order(db_session)
    ticket_id = db_session.execute(
        text(
            """
            INSERT INTO tickets (
              ticket_no, order_id, call_id, type, status, source, opened_at, closed_at
            )
            VALUES (:no, :oid, :cid, 'CHECKIN', 'CLOSED', 'dashboard', now(), now())
            RETURNING id
            """
        ),
        {
            "no": f"TKT-CLO-{uuid.uuid4().hex[:6].upper()}",
            "oid": order_id,
            "cid": call_id,
        },
    ).scalar_one()
    db_session.commit()
    return order_id, call_id, ticket_id


@pytest.mark.integration
def test_ma_005_ticket_detail_includes_symptoms(client, db_session, support_token):
    engine = create_engine(os.environ["DATABASE_URL"])
    order_id = call_id = ticket_id = None
    try:
        order_id, call_id, ticket_id, _checkin_id = _build_needs_callback_ticket(
            client, db_session, support_token
        )
        res = client.get(
            f"/api/v1/tickets/{ticket_id}",
            headers={"Authorization": f"Bearer {support_token}"},
        )
        assert res.status_code == 200
        body = res.json()
        for key in ("ticket", "timeline", "messages", "costs", "symptoms"):
            assert key in body
        assert body["ticket"]["status"] == "NEEDS_CALLBACK"
        assert len(body["messages"]) >= 2
        directions = {m["direction"] for m in body["messages"]}
        assert "outbound" in directions
        assert "inbound" in directions

        symptoms = body["symptoms"]
        assert len(symptoms) == 1
        s0 = symptoms[0]
        assert s0["text"] == SYMPTOM_TEXT
        assert s0["severity"] == "moderate"
        assert "id" in s0 and "created_at" in s0
        assert "T" in s0["created_at"]
    finally:
        if ticket_id is not None:
            _cleanup(engine, order_id=order_id, call_id=call_id, ticket_id=ticket_id)
        engine.dispose()


@pytest.mark.integration
def test_ma_005_ticket_detail_permissions(client, db_session, support_token, rider_token):
    engine = create_engine(os.environ["DATABASE_URL"])
    order_id = call_id = ticket_id = None
    try:
        order_id, call_id, ticket_id, _ = _build_needs_callback_ticket(
            client, db_session, support_token
        )
        path = f"/api/v1/tickets/{ticket_id}"
        customer_token = _login(client, "customer1@no-email.invalid")

        anon = client.get(path)
        assert anon.status_code == 401
        assert "error" in anon.json()
        assert anon.json()["error"]["code"]
        assert "request_id" in anon.json()["error"]

        cust = client.get(path, headers={"Authorization": f"Bearer {customer_token}"})
        assert cust.status_code == 403
        assert cust.json()["error"]["code"] == "FORBIDDEN"
        assert "request_id" in cust.json()["error"]

        rider = client.get(path, headers={"Authorization": f"Bearer {rider_token}"})
        assert rider.status_code == 403
        assert rider.json()["error"]["code"] == "FORBIDDEN"

        missing = uuid.uuid4()
        nf = client.get(
            f"/api/v1/tickets/{missing}",
            headers={"Authorization": f"Bearer {support_token}"},
        )
        assert nf.status_code == 404
        assert nf.json()["error"]["code"] == "TICKET_NOT_FOUND"
        assert "request_id" in nf.json()["error"]
    finally:
        if ticket_id is not None:
            _cleanup(engine, order_id=order_id, call_id=call_id, ticket_id=ticket_id)
        engine.dispose()


@pytest.mark.integration
def test_ma_005_resend_checkin(client, db_session, support_token, caplog):
    engine = create_engine(os.environ["DATABASE_URL"])
    order_id = call_id = ticket_id = closed_order = closed_call = closed_ticket = None
    try:
        order_id, call_id, ticket_id, _ = _build_needs_callback_ticket(
            client, db_session, support_token
        )
        closed_order, closed_call, closed_ticket = _insert_closed_ticket(db_session)
        headers = {"Authorization": f"Bearer {support_token}"}
        tid_str = str(ticket_id)

        with engine.connect() as conn:
            checkins_before = conn.execute(
                text("SELECT count(*) FROM checkins WHERE ticket_id = :tid"),
                {"tid": ticket_id},
            ).scalar_one()
            outbox_before = conn.execute(
                text(
                    """
                    SELECT count(*) FROM outbox
                    WHERE topic = 'checkin.start' AND payload->>'ticket_id' = :tid
                    """
                ),
                {"tid": tid_str},
            ).scalar_one()
            status_before = conn.execute(
                text("SELECT status FROM tickets WHERE id = :id"),
                {"id": ticket_id},
            ).scalar_one()

        with caplog.at_level(logging.INFO):
            ok = client.post(
                f"/api/v1/tickets/{ticket_id}/checkin/resend",
                headers=headers,
            )
        assert ok.status_code == 200, ok.text
        data = ok.json()
        assert SESSION_CODE_RE.match(data["session_code"])
        assert "checkin_id" in data

        with engine.connect() as conn:
            checkins_after = conn.execute(
                text("SELECT count(*) FROM checkins WHERE ticket_id = :tid"),
                {"tid": ticket_id},
            ).scalar_one()
            outbox_after = conn.execute(
                text(
                    """
                    SELECT count(*) FROM outbox
                    WHERE topic = 'checkin.start' AND payload->>'ticket_id' = :tid
                    """
                ),
                {"tid": tid_str},
            ).scalar_one()
            status_after = conn.execute(
                text("SELECT status FROM tickets WHERE id = :id"),
                {"id": ticket_id},
            ).scalar_one()
            new_checkin = conn.execute(
                text(
                    """
                    SELECT id, status, session_code FROM checkins
                    WHERE id = :cid
                    """
                ),
                {"cid": uuid.UUID(data["checkin_id"])},
            ).mappings().one()
            outbox_row = conn.execute(
                text(
                    """
                    SELECT payload FROM outbox
                    WHERE topic = 'checkin.start'
                      AND payload->>'checkin_id' = :cid
                    ORDER BY created_at DESC
                    LIMIT 1
                    """
                ),
                {"cid": data["checkin_id"]},
            ).mappings().one()

        assert checkins_after - checkins_before == 1
        assert outbox_after - outbox_before == 1
        assert status_after == status_before == "NEEDS_CALLBACK"
        assert new_checkin["status"] == "SCHEDULED"
        assert new_checkin["session_code"] == data["session_code"]
        payload = outbox_row["payload"]
        if isinstance(payload, str):
            import json

            payload = json.loads(payload)
        assert payload["checkin_id"] == data["checkin_id"]

        assert any(
            getattr(r, "event", None) == "CHECKIN_RESENT"
            and "Check-in resent for ticket TKT-" in r.getMessage()
            for r in caplog.records
        )

        blocked = client.post(
            f"/api/v1/tickets/{closed_ticket}/checkin/resend",
            headers=headers,
        )
        assert blocked.status_code == 409
        assert blocked.json()["error"]["code"] == "CHECKIN_RESEND_NOT_ALLOWED"

        with engine.connect() as conn:
            closed_checkins = conn.execute(
                text("SELECT count(*) FROM checkins WHERE ticket_id = :tid"),
                {"tid": closed_ticket},
            ).scalar_one()
        assert closed_checkins == 0

        customer_token = _login(client, "customer1@no-email.invalid")
        cust = client.post(
            f"/api/v1/tickets/{ticket_id}/checkin/resend",
            headers={"Authorization": f"Bearer {customer_token}"},
        )
        assert cust.status_code == 403
        assert cust.json()["error"]["code"] == "FORBIDDEN"
    finally:
        if ticket_id is not None:
            _cleanup(engine, order_id=order_id, call_id=call_id, ticket_id=ticket_id)
        if closed_ticket is not None:
            _cleanup(
                engine,
                order_id=closed_order,
                call_id=closed_call,
                ticket_id=closed_ticket,
            )
        engine.dispose()
import hashlib
import hmac
import json
import os
import time

import pytest
from sqlalchemy import create_engine, text


def _sign(body: bytes) -> str:
    secret = os.environ.get("ORDER_WEBHOOK_SECRET", "local-order-webhook-secret")
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def _placed_payload(event_id: str | None = None, order_no: str = "BLK-TEST-001") -> dict:
    return {
        "event_id": event_id or f"evt_{time.time_ns()}",
        "event_type": "order.placed",
        "occurred_at": "2026-12-12T14:58:03+05:30",
        "order": {
            "external_order_id": order_no,
            "store_code": "DS-SAKET-01",
            "customer": {
                "external_user_id": "cust_001",
                "first_name": "Demo",
                "phone_e164": "+919800000101",
                "email": "customer1@no-email.invalid",
                "area_code": "DEL-SAKET",
            },
            "items": [{"sku": "INS-GLA-100", "name": "Insulin", "qty": 1, "price_paise": 89900}],
        },
    }


def test_webhook_bad_signature(client):
    raw = json.dumps(_placed_payload()).encode()
    res = client.post(
        "/webhooks/orders",
        content=raw,
        headers={"Content-Type": "application/json", "X-Signature": "sha256=deadbeef"},
    )
    assert res.status_code == 401


def test_webhook_duplicate_event(client, caplog):
    """Same event_id twice: 202 both times; one webhook row, order, and alert dashboard event."""
    order_no = f"BLK-DUP-{time.time_ns()}"
    payload = _placed_payload(order_no=order_no)
    event_id = payload["event_id"]
    raw = json.dumps(payload).encode()
    headers = {"Content-Type": "application/json", "X-Signature": _sign(raw)}
    first = client.post("/webhooks/orders", content=raw, headers=headers)
    second = client.post("/webhooks/orders", content=raw, headers=headers)
    assert first.status_code == 202
    assert first.json()["duplicate"] is False
    assert second.status_code == 202
    assert second.json()["duplicate"] is True

    engine = create_engine(os.environ["DATABASE_URL"])
    with engine.connect() as conn:
        webhook_rows = conn.execute(
            text("SELECT count(*) FROM webhook_events WHERE event_id = :e"),
            {"e": event_id},
        ).scalar_one()
        order_rows = conn.execute(
            text("SELECT count(*) FROM orders WHERE external_order_id = :o"),
            {"o": order_no},
        ).scalar_one()
        alert_events = conn.execute(
            text(
                """
                SELECT count(*) FROM dashboard_events
                WHERE event_type = 'alert.created'
                  AND payload->>'order_no' = :o
                """
            ),
            {"o": order_no},
        ).scalar_one()
    assert webhook_rows == 1
    assert order_rows == 1
    assert alert_events == 1


def test_delivered_before_placed(client):
    raw = json.dumps(
        {
            "event_id": f"evt_early_{time.time_ns()}",
            "event_type": "order.delivered",
            "order": {"external_order_id": "BLK-NO-PLACE-999"},
            "delivery": {"rider_external_id": "rider_1"},
        }
    ).encode()
    res = client.post(
        "/webhooks/orders",
        content=raw,
        headers={"Content-Type": "application/json", "X-Signature": _sign(raw)},
    )
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "ORDER_NOT_PLACED"


def test_placed_creates_life_saving_alert(client):
    order_no = f"BLK-LS-{time.time_ns()}"
    raw = json.dumps(_placed_payload(order_no=order_no)).encode()
    res = client.post(
        "/webhooks/orders",
        content=raw,
        headers={"Content-Type": "application/json", "X-Signature": _sign(raw)},
    )
    assert res.status_code == 202
    db_url = os.environ["DATABASE_URL"]
    engine = create_engine(db_url)
    with engine.connect() as conn:
        alert = conn.execute(
            text("SELECT alert_status FROM orders WHERE external_order_id = :o"),
            {"o": order_no},
        ).scalar_one()
        assert alert == "NEW"


def test_delivered_twice_no_second_delivered_side_effects(client, caplog):
    import logging

    order_no = f"BLK-2DEL-{time.time_ns()}"
    placed = json.dumps(_placed_payload(order_no=order_no)).encode()
    client.post(
        "/webhooks/orders",
        content=placed,
        headers={"Content-Type": "application/json", "X-Signature": _sign(placed)},
    )
    with caplog.at_level(logging.INFO):
        for i in range(2):
            delivered = json.dumps(
                {
                    "event_id": f"evt_del_once_{time.time_ns()}_{i}",
                    "event_type": "order.delivered",
                    "order": {"external_order_id": order_no},
                    "delivery": {"rider_external_id": "rider_1"},
                }
            ).encode()
            client.post(
                "/webhooks/orders",
                content=delivered,
                headers={"Content-Type": "application/json", "X-Signature": _sign(delivered)},
            )
    delivered_logs = [r for r in caplog.records if getattr(r, "event", "") == "ORDER_DELIVERED"]
    assert len(delivered_logs) == 1


def test_delivered_twice_one_call_row(client):
    order_no = f"BLK-CALL-{time.time_ns()}"
    placed = json.dumps(_placed_payload(order_no=order_no)).encode()
    client.post(
        "/webhooks/orders",
        content=placed,
        headers={"Content-Type": "application/json", "X-Signature": _sign(placed)},
    )
    for _ in range(2):
        delivered = json.dumps(
            {
                "event_id": f"evt_del_{time.time_ns()}",
                "event_type": "order.delivered",
                "order": {"external_order_id": order_no},
                "delivery": {"rider_external_id": "rider_1"},
            }
        ).encode()
        client.post(
            "/webhooks/orders",
            content=delivered,
            headers={"Content-Type": "application/json", "X-Signature": _sign(delivered)},
        )
    engine = create_engine(os.environ["DATABASE_URL"])
    with engine.connect() as conn:
        count = conn.execute(
            text(
                """
                SELECT count(*) FROM calls c
                JOIN orders o ON o.id = c.order_id
                WHERE o.external_order_id = :on
                """
            ),
            {"on": order_no},
        ).scalar_one()
    assert count == 1
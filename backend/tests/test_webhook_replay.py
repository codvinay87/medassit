"""R-129: Replay saved webhook payloads (duplicate, out-of-order, delivered-before-placed)."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "webhooks"


def _sign(body: bytes) -> str:
    secret = os.environ.get("ORDER_WEBHOOK_SECRET", "local-order-webhook-secret")
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def _post_webhook(client, payload: dict, *, expect_status: int) -> dict:
    raw = json.dumps(payload).encode()
    res = client.post(
        "/webhooks/orders",
        content=raw,
        headers={"Content-Type": "application/json", "X-Signature": _sign(raw)},
    )
    assert res.status_code == expect_status, res.text
    if res.content:
        return res.json()
    return {}


def _load(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_replay_duplicate_webhook_event(client):
    payload = _load("duplicate_placed.json")
    suffix = uuid.uuid4().hex[:8]
    payload = json.loads(json.dumps(payload))
    payload["event_id"] = f"replay-dup-{suffix}"
    payload["order"]["external_order_id"] = f"BLK-REPLAY-DUP-{suffix}"
    payload["order"]["customer"]["external_user_id"] = f"cust_replay_dup_{suffix}"
    payload["order"]["customer"]["email"] = f"replay-dup-{suffix}@no-email.invalid"
    payload["order"]["customer"]["phone_e164"] = f"+9198000{int(suffix[:6], 16) % 1000000:06d}"
    event_id = payload["event_id"]
    order_no = payload["order"]["external_order_id"]
    first = _post_webhook(client, payload, expect_status=202)
    second = _post_webhook(client, payload, expect_status=202)
    assert first.get("duplicate") is False
    assert second.get("duplicate") is True

    engine = create_engine(os.environ["DATABASE_URL"])
    with engine.connect() as conn:
        wh_count = conn.execute(
            text("SELECT count(*) FROM webhook_events WHERE event_id = :e"),
            {"e": event_id},
        ).scalar_one()
        order_count = conn.execute(
            text("SELECT count(*) FROM orders WHERE external_order_id = :o"),
            {"o": order_no},
        ).scalar_one()
    assert wh_count == 1
    assert order_count == 1


@pytest.mark.integration
def test_replay_idempotency_key_blocks_duplicate_order(client):
    """Wallet debit uses idempotency_keys; replay duplicate POST must not double-debit."""
    engine = create_engine(os.environ["DATABASE_URL"])
    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "customer1@no-email.invalid",
            "password": os.environ.get("DEMO_SEED_PASSWORD", "demo-password"),
        },
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    cid = client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"}).json()["id"]
    with engine.begin() as conn:
        conn.execute(
            text(
                "UPDATE wallets SET balance_paise = GREATEST(balance_paise, 200000), updated_at = now() WHERE user_id = :u"
            ),
            {"u": cid},
        )
    idem = f"replay-wallet-{time.time_ns()}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Idempotency-Key": idem,
        "Content-Type": "application/json",
    }
    body = {
        "store_code": "DS-SAKET-01",
        "items": [{"sku": "INS-GLA-100", "qty": 1}],
    }
    first = client.post("/api/v1/orders", json=body, headers=headers)
    second = client.post("/api/v1/orders", json=body, headers=headers)
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text
    order_no = first.json()["order_no"]
    assert second.json()["order_no"] == order_no

    engine = create_engine(os.environ["DATABASE_URL"])
    with engine.connect() as conn:
        key_rows = conn.execute(
            text("SELECT count(*) FROM idempotency_keys WHERE key = :k"),
            {"k": idem},
        ).scalar_one()
        order_rows = conn.execute(
            text("SELECT count(*) FROM orders WHERE external_order_id = :o"),
            {"o": order_no},
        ).scalar_one()
    assert key_rows == 1
    assert order_rows == 1


def test_replay_out_of_order_delivered_then_placed(client):
    suffix = uuid.uuid4().hex[:8]
    order_no = f"BLK-REPLAY-OOO-{suffix}"
    delivered = _load("out_of_order_delivered.json")
    delivered["event_id"] = f"replay-ooo-del-{suffix}"
    delivered["order"]["external_order_id"] = order_no
    placed = _load("out_of_order_placed.json")
    placed["event_id"] = f"replay-ooo-placed-{suffix}"
    placed["order"]["external_order_id"] = order_no
    placed["order"]["customer"]["external_user_id"] = f"cust_ooo_{suffix}"
    placed["order"]["customer"]["email"] = f"replay-ooo-{suffix}@no-email.invalid"
    placed["order"]["customer"]["phone_e164"] = f"+9198001{int(suffix[:6], 16) % 1000000:06d}"
    delivered2 = _load("out_of_order_delivered_retry.json")
    delivered2["event_id"] = f"replay-ooo-del2-{suffix}"
    delivered2["order"]["external_order_id"] = order_no
    early = _post_webhook(client, delivered, expect_status=409)
    assert early.get("error", {}).get("code") == "ORDER_NOT_PLACED"
    _post_webhook(client, placed, expect_status=202)
    _post_webhook(client, delivered2, expect_status=202)

    engine = create_engine(os.environ["DATABASE_URL"])
    with engine.connect() as conn:
        status = conn.execute(
            text("SELECT status, alert_status FROM orders WHERE external_order_id = :o"),
            {"o": order_no},
        ).one()
        calls = conn.execute(
            text(
                """
                SELECT count(*) FROM calls c
                JOIN orders o ON o.id = c.order_id
                WHERE o.external_order_id = :on
                """
            ),
            {"on": order_no},
        ).scalar_one()
    assert status[0] == "delivered"
    assert status[1] == "CALL_NOW"
    assert calls == 1


def test_replay_delivered_before_placed_logged(client):
    suffix = uuid.uuid4().hex[:8]
    payload = _load("delivered_before_placed.json")
    payload = json.loads(json.dumps(payload))
    payload["event_id"] = f"replay-dbp-{suffix}"
    payload["order"]["external_order_id"] = f"BLK-REPLAY-NO-PLACE-{suffix}"
    res = _post_webhook(client, payload, expect_status=409)
    assert res.get("error", {}).get("code") == "ORDER_NOT_PLACED"

    engine = create_engine(os.environ["DATABASE_URL"])
    with engine.connect() as conn:
        wh = conn.execute(
            text(
                """
                SELECT status FROM webhook_events
                WHERE event_id = :e
                """
            ),
            {"e": payload["event_id"]},
        ).scalar_one()
        sync_count = conn.execute(
            text(
                """
                SELECT count(*) FROM sync_logs sl
                JOIN webhook_events we ON we.id = sl.webhook_event_id
                WHERE we.event_id = :e
                """
            ),
            {"e": payload["event_id"]},
        ).scalar_one()
        order_count = conn.execute(
            text("SELECT count(*) FROM orders WHERE external_order_id = :o"),
            {"o": payload["order"]["external_order_id"]},
        ).scalar_one()
    assert wh == "FAILED"
    assert sync_count >= 1
    assert order_count == 0
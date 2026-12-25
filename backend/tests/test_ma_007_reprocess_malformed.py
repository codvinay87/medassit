from __future__ import annotations

import json
import logging
import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import SessionLocal
from app.main import app

BAD_WORDS = ("KeyError", "JSONDecodeError", "NoResultFound", "Traceback")


@pytest.fixture(scope="module")
def tc() -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


def _login(tc: TestClient, email: str) -> dict[str, str]:
    pw = os.environ.get("DEMO_SEED_PASSWORD", "demo-password")
    res = tc.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _make_event(event_type: str, payload_json: str, status: str = "FAILED") -> tuple[int, int, str]:
    """Insert a webhook event plus a sync log pointing at it. payload_json is raw JSON text."""
    eid = f"test-ma007-{uuid.uuid4().hex}"
    db = SessionLocal()
    try:
        wh_id = db.execute(
            text(
                """
                INSERT INTO webhook_events (source, event_id, event_type, payload, signature_ok, status, error)
                VALUES ('orders_simulator', :eid, :et, CAST(:p AS jsonb), true, :st, 'simulated_failure')
                RETURNING id
                """
            ),
            {"eid": eid, "et": event_type, "p": payload_json, "st": status},
        ).scalar_one()
        log_id = db.execute(
            text(
                """
                INSERT INTO sync_logs (source, level, message, workflow, webhook_event_id)
                VALUES ('outbox', 'ERROR', 'failed', 'orders_webhook', :wh)
                RETURNING id
                """
            ),
            {"wh": wh_id},
        ).scalar_one()
        db.commit()
        return wh_id, log_id, eid
    finally:
        db.close()


def _reprocess(tc: TestClient, log_id: int, headers: dict[str, str] | None):
    return tc.post(f"/api/v1/admin/sync-logs/{log_id}/reprocess", headers=headers or {})


CASES = {
    "a_delivered_empty": ("order.delivered", "{}"),
    "b_placed_no_store_code": (
        "order.placed",
        json.dumps({"order": {"external_order_id": "MA007-NOSTORECODE", "customer": {}}}),
    ),
    "c_placed_unknown_store": (
        "order.placed",
        json.dumps({"order": {"external_order_id": "MA007-NOSTORE", "store_code": "NO-SUCH-STORE", "customer": {}}}),
    ),
    "d_cancelled_empty_order": ("order.cancelled", json.dumps({"order": {}})),
    "e_string_payload": ("order.delivered", json.dumps("not-json")),
    "f_array_payload": ("order.delivered", "[]"),
}


@pytest.mark.parametrize("case", list(CASES))
def test_ma_007_malformed_payload_is_422(tc, case):
    headers = _login(tc, "admin@demo")
    et, payload = CASES[case]
    _, log_id, _ = _make_event(et, payload)
    r = _reprocess(tc, log_id, headers)
    assert r.status_code == 422, r.text
    err = r.json()["error"]
    assert err["code"] == "REPROCESS_PAYLOAD_INVALID"
    for word in BAD_WORDS:
        assert word not in err["message"]
    assert err["message"] == "The saved webhook payload is damaged and cannot be reprocessed"


def test_ma_007_failed_reprocess_leaves_row_failed_and_no_partial_rows(tc):
    headers = _login(tc, "admin@demo")
    et, payload = CASES["b_placed_no_store_code"]
    wh_id, log_id, _ = _make_event(et, payload)
    r1 = _reprocess(tc, log_id, headers)
    assert r1.status_code == 422, r1.text
    db = SessionLocal()
    try:
        row = db.execute(
            text("SELECT status, error FROM webhook_events WHERE id = :i"), {"i": wh_id}
        ).one()
        assert row.status == "FAILED"
        assert row.error == "REPROCESS_PAYLOAD_INVALID"
        orders = db.execute(
            text("SELECT count(*) FROM orders WHERE external_order_id = 'MA007-NOSTORECODE'")
        ).scalar_one()
        assert orders == 0
        logs = db.execute(text("SELECT count(*) FROM sync_logs WHERE id = :i"), {"i": log_id}).scalar_one()
        assert logs == 1
    finally:
        db.close()
    r2 = _reprocess(tc, log_id, headers)
    assert r2.status_code == 422, r2.text
    assert r2.json()["error"]["code"] == "REPROCESS_PAYLOAD_INVALID"


def test_ma_007_failure_is_logged_in_plain_english(tc, caplog):
    headers = _login(tc, "admin@demo")
    et, payload = CASES["a_delivered_empty"]
    _, log_id, _ = _make_event(et, payload)
    with caplog.at_level(logging.ERROR, logger="medassist"):
        r = _reprocess(tc, log_id, headers)
    assert r.status_code == 422
    expected = f"Admin reprocess failed for sync log {log_id}: REPROCESS_PAYLOAD_INVALID"
    hits = [
        rec for rec in caplog.records
        if rec.levelno == logging.ERROR and expected in rec.getMessage()
    ]
    assert hits, [rec.getMessage() for rec in caplog.records]
    assert "WEBHOOK_REPROCESS_FAILED" in (hits[0].getMessage() + str(getattr(hits[0], "event", "")) + str(hits[0].__dict__))


def test_ma_007_reprocess_is_admin_only(tc):
    et, payload = CASES["a_delivered_empty"]
    wh_id, log_id, _ = _make_event(et, payload)
    support = _login(tc, "support@demo")
    r = _reprocess(tc, log_id, support)
    assert r.status_code == 403, r.text
    assert r.json()["error"]["code"] == "FORBIDDEN"
    r = _reprocess(tc, log_id, None)
    assert r.status_code == 401, r.text
    db = SessionLocal()
    try:
        row = db.execute(
            text("SELECT status, error FROM webhook_events WHERE id = :i"), {"i": wh_id}
        ).one()
        assert row.status == "FAILED"
        assert row.error == "simulated_failure"
    finally:
        db.close()


def test_ma_007_existing_reprocess_codes_unchanged(tc):
    headers = _login(tc, "admin@demo")
    r = _reprocess(tc, 2_000_000_000, headers)
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "SYNC_LOG_NOT_FOUND"

    db = SessionLocal()
    try:
        null_log = db.execute(
            text(
                """
                INSERT INTO sync_logs (source, level, message, workflow, webhook_event_id)
                VALUES ('outbox', 'ERROR', 'no event', 'orders_webhook', NULL) RETURNING id
                """
            )
        ).scalar_one()
        order_no = db.execute(
            text("SELECT external_order_id FROM orders ORDER BY placed_at DESC LIMIT 1")
        ).scalar_one()
        db.commit()
    finally:
        db.close()
    r = _reprocess(tc, null_log, headers)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "REPROCESS_NOT_SUPPORTED"

    payload = json.dumps({"order": {"external_order_id": order_no}, "delivery": {}})
    _, log_id, _ = _make_event("order.delivered", payload)
    r = _reprocess(tc, log_id, headers)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "reprocessed"
    r = _reprocess(tc, log_id, headers)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "ALREADY_PROCESSED"

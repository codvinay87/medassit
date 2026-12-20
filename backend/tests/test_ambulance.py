from __future__ import annotations

import os
import time
import uuid

import pytest
from sqlalchemy import text

from app.db import SessionLocal
from app.domain.geo import haversine_km
from app.services.ambulance import book_ambulance, update_request_status


def test_haversine_known_distance():
    # Delhi Saket-ish to nearby point (~1-2 km)
    d = haversine_km(28.5244, 77.2066, 28.5350, 77.2100)
    assert 0.5 < d < 5.0


def _escalated_ticket_id() -> uuid.UUID:
    db = SessionLocal()
    try:
        ticket_id = db.execute(
            text(
                """
                SELECT t.id FROM tickets t
                WHERE t.status = 'ESCALATED'
                ORDER BY t.opened_at DESC
                LIMIT 1
                """
            )
        ).scalar_one_or_none()
        if ticket_id is None:
            ticket_id = db.execute(
                text(
                    """
                    SELECT t.id FROM tickets t
                    WHERE t.status NOT IN ('CLOSED', 'CANCELLED')
                    ORDER BY t.opened_at DESC
                    LIMIT 1
                    """
                )
            ).scalar_one_or_none()
            if ticket_id is None:
                from tests.seed_fixtures import ensure_ticket_without_symptoms

                ticket_id = ensure_ticket_without_symptoms(db)
            db.execute(
                text("UPDATE tickets SET status = 'ESCALATED', updated_at = now() WHERE id = :id"),
                {"id": ticket_id},
            )
            db.commit()
        return ticket_id
    finally:
        db.close()


def _free_all_drivers(db) -> None:
    db.execute(
        text(
            """
            UPDATE ambulance_requests
            SET status = 'HANDED_OVER', completed_at = now(), updated_at = now()
            WHERE status IN ('REQUESTED','ASSIGNED','EN_ROUTE','ARRIVED')
            """
        )
    )


def test_book_ambulance_idempotent_and_assign():
    db = SessionLocal()
    try:
        _free_all_drivers(db)
        db.commit()
        ticket_id = _escalated_ticket_id()
        agent = db.execute(
            text(
                """
                SELECT u.id, u.email FROM users u
                JOIN user_roles ur ON ur.user_id = u.id
                JOIN roles r ON r.id = ur.role_id AND r.code = 'medical_support'
                LIMIT 1
                """
            )
        ).fetchone()
        key = f"test-book-{uuid.uuid4().hex}"
        r1 = book_ambulance(
            db,
            ticket_id,
            agent_id=agent.id,
            agent_email=agent.email,
            idempotency_key=key,
        )
        db.commit()
        status = db.execute(
            text("SELECT status FROM tickets WHERE id = :id"),
            {"id": ticket_id},
        ).scalar_one()
        assert status == "AMBULANCE_ASSIGNED"
        assert r1["ambulance_request_id"]

        r2 = book_ambulance(
            db,
            ticket_id,
            agent_id=agent.id,
            agent_email=agent.email,
            idempotency_key=key,
        )
        assert r2["ambulance_request_id"] == r1["ambulance_request_id"]
    finally:
        db.close()


def test_en_route_then_arrived_within_ten_seconds():
    db = SessionLocal()
    try:
        row = db.execute(
            text(
                """
                SELECT ar.id, ar.driver_id
                FROM ambulance_requests ar
                WHERE ar.status = 'ASSIGNED'
                ORDER BY ar.requested_at DESC
                LIMIT 1
                """
            )
        ).fetchone()
        if row is None:
            _free_all_drivers(db)
            db.commit()
            ticket_id = _escalated_ticket_id()
            agent = db.execute(
                text(
                    """
                    SELECT u.id, u.email FROM users u
                    JOIN user_roles ur ON ur.user_id = u.id
                    JOIN roles r ON r.id = ur.role_id AND r.code = 'medical_support'
                    LIMIT 1
                    """
                )
            ).fetchone()
            booked = book_ambulance(
                db,
                ticket_id,
                agent_id=agent.id,
                agent_email=agent.email,
                idempotency_key=f"test-arrived-{uuid.uuid4().hex}",
            )
            db.commit()
            row = db.execute(
                text(
                    "SELECT id, driver_id FROM ambulance_requests WHERE id = :id",
                ),
                {"id": booked["ambulance_request_id"]},
            ).fetchone()
        rid, driver_id = row
        update_request_status(db, rid, driver_id, new_status="en_route")
        db.commit()
        deadline = time.time() + 12
        status = "EN_ROUTE"
        while time.time() < deadline and status != "ARRIVED":
            time.sleep(0.5)
            status = db.execute(
                text("SELECT status FROM ambulance_requests WHERE id = :id"),
                {"id": rid},
            ).scalar_one()
        assert status == "ARRIVED"
    finally:
        db.close()


def test_no_free_driver_returns_409(monkeypatch):
    from app.services import ambulance as amb_svc
    from app.shared.errors import AppError

    db = SessionLocal()
    try:
        ticket_id = _escalated_ticket_id()
        agent = db.execute(
            text(
                """
                SELECT u.id, u.email FROM users u
                JOIN user_roles ur ON ur.user_id = u.id
                JOIN roles r ON r.id = ur.role_id AND r.code = 'medical_support'
                LIMIT 1
                """
            )
        ).fetchone()
        monkeypatch.setattr(amb_svc, "list_free_drivers_by_distance", lambda *a, **k: [])
        with pytest.raises(AppError) as exc:
            book_ambulance(
                db,
                ticket_id,
                agent_id=agent.id,
                agent_email=agent.email,
                idempotency_key=f"no-driver-{uuid.uuid4().hex}",
            )
        assert exc.value.code == "NO_FREE_DRIVER"
        assert exc.value.status_code == 409
        st = db.execute(
            text("SELECT status FROM tickets WHERE id = :id"),
            {"id": ticket_id},
        ).scalar_one()
        assert st == "ESCALATED"
        db.rollback()
    finally:
        db.close()


def test_reprocess_second_call_409(client):
    import json

    admin_pw = os.environ.get("DEMO_SEED_PASSWORD", "demo-password")
    login = client.post("/api/v1/auth/login", json={"email": "admin@demo", "password": admin_pw})
    assert login.status_code == 200
    token = login.json()["access_token"]
    db = SessionLocal()
    eid = f"test-reprocess-{uuid.uuid4().hex}"
    try:
        order_no = db.execute(
            text("SELECT external_order_id FROM orders ORDER BY placed_at DESC LIMIT 1")
        ).scalar_one()
        payload = json.dumps({"order": {"external_order_id": order_no}, "delivery": {}})
        wh_id = db.execute(
            text(
                """
                INSERT INTO webhook_events (source, event_id, event_type, payload, signature_ok, status, error)
                VALUES (
                  'orders_simulator', :eid, 'order.delivered',
                  CAST(:payload AS jsonb), true, 'FAILED', 'simulated_failure'
                )
                RETURNING id
                """
            ),
            {"eid": eid, "payload": payload},
        ).scalar_one()
        log_id = db.execute(
            text(
                """
                INSERT INTO sync_logs (source, level, message, workflow, webhook_event_id)
                VALUES ('outbox', 'ERROR', 'failed', 'orders_webhook', :wh_id)
                RETURNING id
                """
            ),
            {"wh_id": wh_id},
        ).scalar_one()
        db.commit()
    finally:
        db.close()

    headers = {"Authorization": f"Bearer {token}"}
    r1 = client.post(f"/api/v1/admin/sync-logs/{log_id}/reprocess", headers=headers)
    assert r1.status_code == 200, r1.text
    r2 = client.post(f"/api/v1/admin/sync-logs/{log_id}/reprocess", headers=headers)
    assert r2.status_code == 409
    assert r2.json()["error"]["code"] == "ALREADY_PROCESSED"


def test_n8n_error_webhook_202(client):
    token = os.environ.get("INTERNAL_TOKEN", "local-dev-internal-token-change-me")
    res = client.post(
        "/webhooks/n8n/error",
        headers={"X-Internal-Token": token},
        json={
            "workflow": "WF3 Sheets live-status mirror",
            "node": "Upsert Sheet Row",
            "message": "Google Sheets quota",
            "execution_id": f"exec-{uuid.uuid4().hex[:8]}",
            "execution_url": "http://localhost:5678/execution/1",
        },
    )
    assert res.status_code == 202
    db = SessionLocal()
    try:
        count = db.execute(
            text("SELECT count(*) FROM sync_logs WHERE source = 'n8n' AND workflow LIKE 'WF3%'")
        ).scalar_one()
        assert count >= 1
    finally:
        db.close()
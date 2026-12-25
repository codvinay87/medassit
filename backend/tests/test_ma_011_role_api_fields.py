"""MA-011 AC-9 / AC-10: additive rider and store fields, and role 403 matrix."""

from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import text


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


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _insert_order(db, *, sku: str, ext: str) -> uuid.UUID:
    order_id = db.execute(
        text(
            """
            INSERT INTO orders (
              external_order_id, customer_id, store_id, address_id,
              status, has_life_saving, alert_status, placed_at
            )
            SELECT :ext, u.id, s.id, a.id, 'packed',
                   (SELECT is_life_saving FROM medicines WHERE sku = :sku),
                   'NONE', now()
            FROM users u
            JOIN addresses a ON a.user_id = u.id
            CROSS JOIN stores s
            WHERE u.email = 'customer1@no-email.invalid' AND s.code = 'DS-SAKET-01'
            LIMIT 1
            RETURNING id
            """
        ),
        {"ext": ext, "sku": sku},
    ).scalar_one()
    db.execute(
        text(
            """
            INSERT INTO order_items (order_id, medicine_id, qty, price_paise)
            SELECT :oid, id, 2, price_paise FROM medicines WHERE sku = :sku
            """
        ),
        {"oid": order_id, "sku": sku},
    )
    return order_id


@pytest.mark.integration
def test_ma_011_additive_fields(client, db_session):
    tag = uuid.uuid4().hex[:8]
    ls_ext, std_ext = f"BLK-MA011-L-{tag}", f"BLK-MA011-S-{tag}"
    order_ids: list[uuid.UUID] = []
    try:
        ls_id = _insert_order(db_session, sku="INS-GLA-100", ext=ls_ext)
        std_id = _insert_order(db_session, sku="MED-010", ext=std_ext)
        order_ids = [ls_id, std_id]
        for oid in order_ids:
            db_session.execute(
                text(
                    """
                    INSERT INTO deliveries (order_id, rider_id, status)
                    SELECT :oid, u.id, 'assigned' FROM users u WHERE u.email = 'rider1@demo'
                    """
                ),
                {"oid": oid},
            )
        db_session.commit()

        rider = _login(client, "rider1@demo")
        res = client.get("/api/v1/deliveries?mine=true", headers=_auth(rider))
        assert res.status_code == 200, res.text
        by_no = {d["order_no"]: d for d in res.json()["deliveries"]}
        for key in ("delivery_id", "status", "order_id", "order_no", "order_status"):
            assert key in by_no[ls_ext]
        assert by_no[ls_ext]["has_life_saving"] is True
        assert by_no[std_ext]["has_life_saving"] is False
        for ext in (ls_ext, std_ext):
            assert isinstance(by_no[ext]["has_life_saving"], bool)
            assert by_no[ext]["area_name"]
            assert by_no[ext]["store_code"] == "DS-SAKET-01"

        store = _login(client, "store1@demo")
        res = client.get("/api/v1/store/orders", headers=_auth(store))
        assert res.status_code == 200, res.text
        by_no = {o["order_no"]: o for o in res.json()["orders"]}
        for key in ("order_id", "order_no", "status", "customer_name", "placed_at"):
            assert key in by_no[ls_ext]
        assert by_no[ls_ext]["has_life_saving"] is True
        assert by_no[std_ext]["has_life_saving"] is False
        for ext in (ls_ext, std_ext):
            assert isinstance(by_no[ext]["item_count"], int)
            assert by_no[ext]["item_count"] == 2
            assert by_no[ext]["store_code"] == "DS-SAKET-01"
    finally:
        db_session.rollback()
        for oid in order_ids:
            db_session.execute(text("DELETE FROM deliveries WHERE order_id = :o"), {"o": oid})
            db_session.execute(text("DELETE FROM orders WHERE id = :o"), {"o": oid})
        db_session.commit()


@pytest.mark.integration
def test_ma_011_role_api_403_matrix(client):
    rider = _login(client, "rider1@demo")
    store = _login(client, "store1@demo")
    support = _login(client, "support@demo")
    driver = _login(client, "driver1@demo")
    ticket = uuid.uuid4()

    calls = [
        client.get("/api/v1/store/orders", headers=_auth(rider)),
        client.get("/api/v1/deliveries?mine=true", headers=_auth(store)),
        client.get("/api/v1/ambulance-requests?mine=true", headers=_auth(support)),
        client.get("/api/v1/store/orders", headers=_auth(driver)),
        client.post(
            f"/api/v1/tickets/{ticket}/ambulance-requests",
            headers={**_auth(driver), "Idempotency-Key": f"ma011-{ticket}"},
        ),
    ]
    for res in calls:
        assert res.status_code == 403, res.text
        assert res.json()["error"]["code"] == "FORBIDDEN"

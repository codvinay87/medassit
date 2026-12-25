from __future__ import annotations

import logging
import os

import pytest
from sqlalchemy import create_engine, text


def _login(client, email: str) -> dict:
    return client.post(
        "/api/v1/auth/login",
        json={
            "email": email,
            "password": os.environ.get("DEMO_SEED_PASSWORD", "demo-password"),
        },
    ).json()


@pytest.mark.integration
def test_customer_cannot_access_alerts(client):
    login = _login(client, "customer1@no-email.invalid")
    res = client.get("/api/v1/alerts", headers={"Authorization": f"Bearer {login['access_token']}"})
    assert res.status_code == 403


@pytest.mark.integration
def test_store_operator_catalog_forbidden(client):
    login = _login(client, "store1@demo")
    res = client.get("/api/v1/catalog", headers={"Authorization": f"Bearer {login['access_token']}"})
    assert res.status_code == 403


@pytest.mark.integration
def test_r050_store_operator_forbidden_other_store_order(client):
    """Use seed data only — never insert orders in this test."""
    url = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://medassist:medassist@localhost:5433/medassist",
    )
    engine = create_engine(url)
    with engine.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT o.id FROM orders o
                JOIN stores s ON s.id = o.store_id
                WHERE s.code = 'DS-CP-01'
                LIMIT 1
                """
            )
        ).fetchone()
    if row is None:
        pytest.fail("seed missing: run make seed")
    order_id = row[0]
    login = _login(client, "store1@demo")
    res = client.get(
        f"/api/v1/orders/{order_id}",
        headers={"Authorization": f"Bearer {login['access_token']}"},
    )
    assert res.status_code == 403


@pytest.mark.integration
def test_r070_cannot_remove_own_admin(client):
    login = _login(client, "admin@demo")
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    me = client.get("/api/v1/me", headers=headers).json()
    res = client.put(
        f"/api/v1/admin/users/{me['id']}/roles",
        headers=headers,
        json={"roles": ["medical_support"]},
    )
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "CANNOT_REMOVE_OWN_ADMIN"


@pytest.mark.integration
def test_admin_roles_update_logs(client, caplog):
    admin = _login(client, "admin@demo")
    headers = {"Authorization": f"Bearer {admin['access_token']}"}
    users = client.get("/api/v1/admin/users", headers=headers)
    target = next(u for u in users.json()["users"] if u["email"] == "rider1@demo")
    new_roles = list(dict.fromkeys([*target["roles"], "customer"]))
    with caplog.at_level(logging.INFO):
        res = client.put(
            f"/api/v1/admin/users/{target['id']}/roles",
            headers=headers,
            json={"roles": new_roles},
        )
    assert res.status_code == 200
    assert any(getattr(r, "event", None) == "ROLES_UPDATED" for r in caplog.records)
    client.put(
        f"/api/v1/admin/users/{target['id']}/roles",
        headers=headers,
        json={"roles": target["roles"]},
    )


@pytest.mark.integration
def test_r064_delivered_twice_emits_order_delivered_once(client, caplog):
    url = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://medassist:medassist@localhost:5433/medassist",
    )
    engine = create_engine(url)
    with engine.begin() as conn:
        rider_id = conn.execute(
            text("SELECT id FROM users WHERE email = 'rider1@demo'")
        ).scalar_one()
        order_id = conn.execute(
            text(
                """
                INSERT INTO orders (
                  external_order_id, customer_id, store_id, address_id,
                  status, has_life_saving, alert_status, placed_at
                )
                SELECT
                  :ext, u.id, s.id, a.id,
                  'out_for_delivery', false, 'NONE', now()
                FROM users u
                JOIN addresses a ON a.user_id = u.id
                CROSS JOIN stores s
                WHERE u.email = 'customer1@no-email.invalid' AND s.code = 'DS-SAKET-01'
                LIMIT 1
                RETURNING id
                """
            ),
            {"ext": f"BLK-RIDER-TEST-{os.getpid()}"},
        ).scalar_one()
        delivery_id = conn.execute(
            text(
                """
                INSERT INTO deliveries (order_id, rider_id, status)
                VALUES (:oid, :rid, 'picked_up')
                RETURNING id
                """
            ),
            {"oid": order_id, "rid": rider_id},
        ).scalar_one()

    login = _login(client, "rider1@demo")
    headers = {"Authorization": f"Bearer {login['access_token']}"}
    with caplog.at_level(logging.INFO):
        first = client.post(
            f"/api/v1/deliveries/{delivery_id}/status",
            headers=headers,
            json={"status": "delivered"},
        )
        second = client.post(
            f"/api/v1/deliveries/{delivery_id}/status",
            headers=headers,
            json={"status": "delivered"},
        )
    assert first.status_code == 200
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "INVALID_TRANSITION"
    delivered_logs = [r for r in caplog.records if getattr(r, "event", "") == "ORDER_DELIVERED"]
    assert len(delivered_logs) == 1


@pytest.mark.integration
def test_rider_deliveries_list(client):
    login = _login(client, "rider1@demo")
    res = client.get(
        "/api/v1/deliveries?mine=true",
        headers={"Authorization": f"Bearer {login['access_token']}"},
    )
    assert res.status_code == 200
    assert "deliveries" in res.json()
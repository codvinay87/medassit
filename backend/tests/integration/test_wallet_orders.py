from __future__ import annotations

import os
import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import create_engine, text


def _customer_headers(client):
    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "customer1@no-email.invalid",
            "password": os.environ.get("DEMO_SEED_PASSWORD", "demo-password"),
        },
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _ensure_min_balance(engine, customer_id: str, min_paise: int = 150_000) -> None:
    with engine.begin() as conn:
        bal = conn.execute(
            text("SELECT balance_paise FROM wallets WHERE user_id = :u"),
            {"u": customer_id},
        ).scalar_one()
        if int(bal) >= min_paise:
            return
        topup = min_paise - int(bal)
        conn.execute(
            text(
                "UPDATE wallets SET balance_paise = balance_paise + :t, updated_at = now() WHERE user_id = :u"
            ),
            {"u": customer_id, "t": topup},
        )
        new_bal = conn.execute(
            text("SELECT balance_paise FROM wallets WHERE user_id = :u"),
            {"u": customer_id},
        ).scalar_one()
        conn.execute(
            text(
                """
                INSERT INTO wallet_transactions (user_id, type, amount_paise, balance_after_paise)
                VALUES (:u, 'seed_credit', :amt, :bal)
                """
            ),
            {"u": customer_id, "amt": topup, "bal": new_bal},
        )


def _counts(engine, customer_id: str) -> tuple[int, int, int]:
    with engine.connect() as conn:
        bal = conn.execute(
            text("SELECT balance_paise FROM wallets WHERE user_id = :u"),
            {"u": customer_id},
        ).scalar_one()
        orders = conn.execute(
            text("SELECT count(*) FROM orders WHERE customer_id = :u"),
            {"u": customer_id},
        ).scalar_one()
        txns = conn.execute(
            text("SELECT count(*) FROM wallet_transactions WHERE user_id = :u"),
            {"u": customer_id},
        ).scalar_one()
    return int(bal), int(orders), int(txns)


@pytest.mark.integration
def test_r039_insufficient_balance_leaves_db_unchanged(client):
    url = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://medassist:medassist@localhost:5433/medassist",
    )
    engine = create_engine(url)
    headers = _customer_headers(client)
    me = client.get("/api/v1/me", headers=headers).json()
    cid = me["id"]
    _ensure_min_balance(engine, cid)
    bal0, orders0, txns0 = _counts(engine, cid)

    catalog = client.get("/api/v1/catalog", headers=headers).json()
    cheap = min(catalog["items"], key=lambda x: x["price_paise"])
    qty = bal0 // max(cheap["price_paise"], 1) + 10

    bad = client.post(
        "/api/v1/orders",
        headers={**headers, "Idempotency-Key": f"wallet-402-{uuid.uuid4().hex}"},
        json={"store_code": "DS-SAKET-01", "items": [{"sku": cheap["sku"], "qty": qty}]},
    )
    assert bad.status_code == 402
    assert bad.json()["error"]["code"] == "INSUFFICIENT_BALANCE"

    bal1, orders1, txns1 = _counts(engine, cid)
    assert bal1 == bal0
    assert orders1 == orders0
    assert txns1 == txns0


@pytest.mark.integration
def test_r039_idempotency_debits_once(client):
    url = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://medassist:medassist@localhost:5433/medassist",
    )
    engine = create_engine(url)
    headers = _customer_headers(client)
    cid = client.get("/api/v1/me", headers=headers).json()["id"]
    _ensure_min_balance(engine, cid)
    wallet0 = client.get("/api/v1/me/wallet", headers=headers).json()["balance_paise"]
    catalog = client.get("/api/v1/catalog", headers=headers).json()
    cheap = min(catalog["items"], key=lambda x: x["price_paise"])
    key = f"wallet-idem-{uuid.uuid4().hex}"
    body = {"store_code": "DS-SAKET-01", "items": [{"sku": cheap["sku"], "qty": 1}]}

    first = client.post(
        "/api/v1/orders",
        headers={**headers, "Idempotency-Key": key},
        json=body,
    )
    assert first.status_code == 200
    out = first.json()
    assert out["duplicate"] is False

    second = client.post(
        "/api/v1/orders",
        headers={**headers, "Idempotency-Key": key},
        json=body,
    )
    assert second.status_code == 200
    assert second.json()["duplicate"] is True
    assert second.json()["order_no"] == out["order_no"]

    wallet1 = client.get("/api/v1/me/wallet", headers=headers).json()["balance_paise"]
    assert wallet1 == wallet0 - out["total_paise"]


@pytest.mark.integration
def test_r039_parallel_orders_one_wins(client):
    headers = _customer_headers(client)
    url = os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://medassist:medassist@localhost:5433/medassist",
    )
    engine = create_engine(url)
    me = client.get("/api/v1/me", headers=headers).json()
    cid = me["id"]
    _ensure_min_balance(engine, cid)

    catalog = client.get("/api/v1/catalog", headers=headers).json()
    sku = min(catalog["items"], key=lambda x: x["price_paise"])["sku"]
    price = next(i["price_paise"] for i in catalog["items"] if i["sku"] == sku)
    bal, _, _ = _counts(engine, cid)
    if bal < price * 3:
        pytest.skip("customer wallet too low for parallel test")
    # One order fits alone; two sequential debits cannot both fit.
    qty = max(1, bal // (2 * price) + 1)
    assert qty * price < bal, "test setup: one order must fit in wallet"
    assert 2 * qty * price > bal, "test setup: two orders must exceed wallet"

    def place(tag: str):
        return client.post(
            "/api/v1/orders",
            headers={**headers, "Idempotency-Key": f"parallel-{tag}-{uuid.uuid4().hex}"},
            json={"store_code": "DS-SAKET-01", "items": [{"sku": sku, "qty": qty}]},
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        r1, r2 = list(pool.map(place, ("a", "b")))

    statuses = sorted([r1.status_code, r2.status_code])
    assert statuses == [200, 402] or statuses == [402, 200]
    final_bal, _, _ = _counts(engine, cid)
    assert final_bal >= 0
from __future__ import annotations

import json
import logging
import time
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import log_event
from app.services.alerts import emit_dashboard_event, log_alert_sent, log_life_saving_detected
from app.shared.errors import AppError

logger = logging.getLogger("medassist")


def get_wallet_snapshot(db: Session, user_id: UUID) -> dict[str, Any]:
    balance = db.execute(
        text("SELECT balance_paise FROM wallets WHERE user_id = :u"),
        {"u": user_id},
    ).scalar_one_or_none()
    if balance is None:
        raise AppError("WALLET_NOT_FOUND", "Wallet not found", 404)
    txns = db.execute(
        text(
            """
            SELECT id, type, amount_paise, balance_after_paise, order_id, created_at
            FROM wallet_transactions
            WHERE user_id = :u
            ORDER BY created_at DESC
            LIMIT 50
            """
        ),
        {"u": user_id},
    ).mappings().all()
    return {
        "balance_paise": int(balance),
        "currency": "INR",
        "transactions": [
            {
                "id": str(t["id"]),
                "type": t["type"],
                "amount_paise": int(t["amount_paise"]),
                "balance_after_paise": int(t["balance_after_paise"]),
                "order_id": str(t["order_id"]) if t["order_id"] else None,
                "created_at": t["created_at"].isoformat(),
            }
            for t in txns
        ],
    }


def _cached_idempotency(db: Session, key: str) -> dict[str, Any] | None:
    cached = db.execute(
        text("SELECT response_body FROM idempotency_keys WHERE key = :k"),
        {"k": key},
    ).scalar_one_or_none()
    if cached is None:
        return None
    return cached if isinstance(cached, dict) else json.loads(cached)


def place_customer_order(
    db: Session,
    *,
    customer_id: UUID,
    store_code: str,
    items: list[dict[str, Any]],
    idempotency_key: str,
) -> dict[str, Any]:
    cached = _cached_idempotency(db, idempotency_key)
    if cached is not None:
        return {**cached, "duplicate": True}

    if not items:
        raise AppError("VALIDATION_ERROR", "At least one line item required", 422)

    store_id = db.execute(
        text("SELECT id FROM stores WHERE code = :c"),
        {"c": store_code},
    ).scalar_one_or_none()
    if store_id is None:
        raise AppError("STORE_NOT_FOUND", f"Unknown store {store_code}", 404)

    address_id = db.execute(
        text(
            """
            SELECT id FROM addresses WHERE user_id = :u ORDER BY created_at LIMIT 1
            """
        ),
        {"u": customer_id},
    ).scalar_one_or_none()
    if address_id is None:
        raise AppError("ADDRESS_NOT_FOUND", "Customer has no delivery address", 422)

    line_totals: list[tuple[UUID, int, int, str, bool, str]] = []
    total_paise = 0
    life_saving = False
    life_name = ""
    for line in items:
        sku = line["sku"]
        qty = int(line["qty"])
        if qty < 1:
            raise AppError("VALIDATION_ERROR", "qty must be positive", 422)
        med = db.execute(
            text(
                """
                SELECT id, price_paise, is_life_saving, name
                FROM medicines WHERE sku = :sku
                """
            ),
            {"sku": sku},
        ).fetchone()
        if med is None:
            raise AppError("MEDICINE_NOT_FOUND", f"Unknown SKU {sku}", 404)
        line_total = int(med.price_paise) * qty
        total_paise += line_total
        if med.is_life_saving:
            life_saving = True
            life_name = med.name
        line_totals.append((med.id, qty, int(med.price_paise), sku, med.is_life_saving, med.name))

    wallet_row = db.execute(
        text("SELECT balance_paise FROM wallets WHERE user_id = :u FOR UPDATE"),
        {"u": customer_id},
    ).fetchone()
    if wallet_row is None:
        raise AppError("WALLET_NOT_FOUND", "Wallet not found", 404)
    balance = int(wallet_row.balance_paise)
    if balance < total_paise:
        raise AppError(
            "INSUFFICIENT_BALANCE",
            f"Need ₹{total_paise / 100:.2f} but wallet has ₹{balance / 100:.2f}",
            402,
        )

    external_order_id = f"BLK-{int(time.time() * 1000)}"
    order_id = db.execute(
        text(
            """
            INSERT INTO orders (
              external_order_id, customer_id, store_id, address_id,
              status, has_life_saving, alert_status, placed_at
            ) VALUES (
              :ext, :cust, :store, :addr,
              'placed', :ls, :alert, now()
            )
            RETURNING id
            """
        ),
        {
            "ext": external_order_id,
            "cust": customer_id,
            "store": store_id,
            "addr": address_id,
            "ls": life_saving,
            "alert": "NEW" if life_saving else "NONE",
        },
    ).scalar_one()

    for med_id, qty, price_paise, _sku, _ls, _name in line_totals:
        db.execute(
            text(
                """
                INSERT INTO order_items (order_id, medicine_id, qty, price_paise)
                VALUES (:oid, :mid, :qty, :price)
                """
            ),
            {"oid": order_id, "mid": med_id, "qty": qty, "price": price_paise},
        )

    new_balance = balance - total_paise
    db.execute(
        text(
            """
            UPDATE wallets SET balance_paise = :bal, updated_at = now()
            WHERE user_id = :u
            """
        ),
        {"u": customer_id, "bal": new_balance},
    )
    db.execute(
        text(
            """
            INSERT INTO wallet_transactions
              (user_id, order_id, type, amount_paise, balance_after_paise)
            VALUES (:u, :oid, 'order_debit', :amt, :bal)
            """
        ),
        {"u": customer_id, "oid": order_id, "amt": total_paise, "bal": new_balance},
    )

    log_event(
        logger,
        logging.INFO,
        "ORDER_PLACED",
        f"Order {external_order_id} placed by customer wallet debit ₹{total_paise / 100:.2f} (balance ₹{new_balance / 100:.2f})",
    )

    if life_saving:
        log_life_saving_detected(external_order_id, life_name or "life-saving SKU")
        evt = emit_dashboard_event(
            db,
            "alert.created",
            {"order_no": external_order_id, "alert_status": "NEW"},
        )
        log_alert_sent(external_order_id, evt)

    response = {
        "order_id": str(order_id),
        "order_no": external_order_id,
        "status": "placed",
        "total_paise": total_paise,
        "wallet_balance_paise": new_balance,
        "duplicate": False,
    }
    db.execute(
        text(
            """
            INSERT INTO idempotency_keys (key, response_body)
            VALUES (:k, CAST(:body AS jsonb))
            """
        ),
        {"k": idempotency_key, "body": json.dumps(response)},
    )
    return response


def list_customer_orders(db: Session, customer_id: UUID) -> list[dict[str, Any]]:
    rows = db.execute(
        text(
            """
            SELECT id, external_order_id, status, has_life_saving, placed_at, delivered_at
            FROM orders
            WHERE customer_id = :u
            ORDER BY placed_at DESC NULLS LAST, created_at DESC
            """
        ),
        {"u": customer_id},
    ).mappings().all()
    return [
        {
            "order_id": str(r["id"]),
            "order_no": r["external_order_id"],
            "status": r["status"],
            "has_life_saving": r["has_life_saving"],
            "placed_at": r["placed_at"].isoformat() if r["placed_at"] else None,
            "delivered_at": r["delivered_at"].isoformat() if r["delivered_at"] else None,
        }
        for r in rows
    ]
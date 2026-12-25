from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import log_event
from app.services.alerts import (
    emit_dashboard_event,
    log_alert_sent,
    log_life_saving_detected,
    log_order_delivered,
)
from app.shared.errors import AppError
from app.shared.security import hash_password

logger = logging.getLogger("medassist")


def record_webhook_received(
    db: Session, *, source: str, event_id: str, event_type: str, payload: dict[str, Any]
) -> bool:
    """Insert webhook row; return False if duplicate event_id."""
    row = db.execute(
        text(
            """
            INSERT INTO webhook_events (source, event_id, event_type, payload, signature_ok, status)
            VALUES (:source, :event_id, :event_type, CAST(:payload AS jsonb), true, 'RECEIVED')
            ON CONFLICT (event_id) DO NOTHING
            RETURNING id
            """
        ),
        {
            "source": source,
            "event_id": event_id,
            "event_type": event_type,
            "payload": json.dumps(payload),
        },
    ).fetchone()
    return row is not None


def mark_webhook_processed(db: Session, event_id: str, *, failed: bool = False, error: str | None = None) -> None:
    db.execute(
        text(
            """
            UPDATE webhook_events
            SET status = :st, processed_at = now(), error = :err
            WHERE event_id = :event_id
            """
        ),
        {
            "event_id": event_id,
            "st": "FAILED" if failed else "PROCESSED",
            "err": error,
        },
    )


def _get_customer_id(db: Session, customer: dict[str, Any]) -> UUID:
    ext = customer["external_user_id"]
    existing = db.execute(
        text("SELECT id FROM users WHERE external_user_id = :ext"),
        {"ext": ext},
    ).scalar_one_or_none()
    if existing:
        return existing

    area_id = db.execute(
        text("SELECT id FROM areas WHERE code = :code"),
        {"code": customer["area_code"]},
    ).scalar_one()
    uid = db.execute(
        text(
            """
            INSERT INTO users (
              full_name, email, phone_e164, password_hash, external_user_id, telegram_chat_id
            ) VALUES (
              :name, :email, :phone, :ph, :ext, :tg
            ) RETURNING id
            """
        ),
        {
            "name": customer.get("first_name", "Customer"),
            "email": customer.get("email"),
            "phone": customer["phone_e164"],
            "ph": hash_password("webhook-customer-not-used"),
            "ext": ext,
            "tg": customer.get("telegram_chat_id"),
        },
    ).scalar_one()
    db.execute(
        text(
            """
            INSERT INTO user_roles (user_id, role_id)
            SELECT :uid, id FROM roles WHERE code = 'customer'
            """
        ),
        {"uid": uid},
    )
    if not db.execute(
        text("SELECT 1 FROM addresses WHERE user_id = :u"),
        {"u": uid},
    ).scalar_one_or_none():
        db.execute(
            text(
                """
                INSERT INTO addresses (user_id, area_id, label, line1, pincode, lat, lon)
                VALUES (:u, :a, 'Delivery', 'Webhook address pending', '110017', 28.5244, 77.2066)
                """
            ),
            {"u": uid, "a": area_id},
        )
    db.execute(
        text(
            """
            INSERT INTO wallets (user_id, balance_paise) VALUES (:u, 0)
            ON CONFLICT DO NOTHING
            """
        ),
        {"u": uid},
    )
    return uid


def process_order_placed(db: Session, body: dict[str, Any]) -> None:
    order = body["order"]
    store_id = db.execute(
        text("SELECT id FROM stores WHERE code = :code"),
        {"code": order["store_code"]},
    ).scalar_one()
    customer_id = _get_customer_id(db, order["customer"])
    address_id = db.execute(
        text(
            """
            SELECT id FROM addresses WHERE user_id = :u ORDER BY created_at LIMIT 1
            """
        ),
        {"u": customer_id},
    ).scalar_one()

    life_saving = False
    life_name = ""
    items = order.get("items") or []
    for item in items:
        med = db.execute(
            text("SELECT id, is_life_saving, name FROM medicines WHERE sku = :sku"),
            {"sku": item["sku"]},
        ).fetchone()
        if med and med.is_life_saving:
            life_saving = True
            life_name = med.name

    occurred = body.get("occurred_at")
    placed_at = datetime.fromisoformat(occurred) if occurred else datetime.now(UTC)

    inserted = db.execute(
        text(
            """
            INSERT INTO orders (
              external_order_id, customer_id, store_id, address_id,
              status, has_life_saving, alert_status, placed_at
            ) VALUES (
              :ext_id, :cust, :store, :addr,
              'placed', :ls, :alert, :placed
            )
            ON CONFLICT (external_order_id) DO NOTHING
            RETURNING id, has_life_saving
            """
        ),
        {
            "ext_id": order["external_order_id"],
            "cust": customer_id,
            "store": store_id,
            "addr": address_id,
            "ls": life_saving,
            "alert": "NEW" if life_saving else "NONE",
            "placed": placed_at,
        },
    ).fetchone()
    if inserted is None:
        return
    order_id = inserted.id
    life_saving = bool(inserted.has_life_saving)

    for item in items:
        med_id = db.execute(
            text("SELECT id FROM medicines WHERE sku = :sku"),
            {"sku": item["sku"]},
        ).scalar_one()
        db.execute(
            text(
                """
                INSERT INTO order_items (order_id, medicine_id, qty, price_paise)
                SELECT :oid, :mid, :qty, :price
                WHERE NOT EXISTS (
                  SELECT 1 FROM order_items WHERE order_id = :oid AND medicine_id = :mid
                )
                """
            ),
            {
                "oid": order_id,
                "mid": med_id,
                "qty": item["qty"],
                "price": item.get("price_paise", 0),
            },
        )

    if life_saving:
        log_life_saving_detected(order["external_order_id"], life_name or "life-saving SKU")
        evt = emit_dashboard_event(
            db,
            "alert.created",
            {"order_no": order["external_order_id"], "alert_status": "NEW"},
        )
        log_alert_sent(order["external_order_id"], evt)


def process_order_delivered(db: Session, body: dict[str, Any]) -> None:
    ext_id = body["order"]["external_order_id"]
    row = db.execute(
        text("SELECT id, alert_status, status FROM orders WHERE external_order_id = :ext"),
        {"ext": ext_id},
    ).fetchone()
    if row is None:
        raise AppError("ORDER_NOT_PLACED", f"Order {ext_id} was not placed yet", 409)
    if row.status == "delivered":
        return

    rider_ext = body.get("delivery", {}).get("rider_external_id", "rider_unknown")
    rider_id = db.execute(
        text("SELECT id FROM users WHERE external_user_id = :ext"),
        {"ext": rider_ext},
    ).scalar_one_or_none()
    if rider_id is None:
        rider_id = db.execute(
            text("SELECT id FROM users WHERE external_user_id LIKE 'rider_%' LIMIT 1")
        ).scalar_one()

    db.execute(
        text(
            """
            UPDATE orders
            SET status = 'delivered', alert_status = 'CALL_NOW',
                delivered_at = COALESCE(CAST(:delivered AS timestamptz), now()),
                updated_at = now()
            WHERE id = :id
            """
        ),
        {"id": row.id, "delivered": body.get("delivery", {}).get("delivered_at")},
    )

    existing_call = db.execute(
        text("SELECT id FROM calls WHERE order_id = :oid"),
        {"oid": row.id},
    ).scalar_one_or_none()
    if existing_call is None:
        db.execute(
            text(
                """
                INSERT INTO calls (order_id, status) VALUES (:oid, 'PENDING')
                """
            ),
            {"oid": row.id},
        )

    log_order_delivered(ext_id, rider_ext)
    emit_dashboard_event(
        db,
        "alert.updated",
        {"order_no": ext_id, "alert_status": "CALL_NOW"},
    )


def process_order_cancelled(db: Session, body: dict[str, Any]) -> None:
    ext_id = body["order"]["external_order_id"]
    db.execute(
        text(
            """
            UPDATE orders SET status = 'cancelled', alert_status = 'DONE', updated_at = now()
            WHERE external_order_id = :ext
            """
        ),
        {"ext": ext_id},
    )
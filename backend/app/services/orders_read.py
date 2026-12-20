from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.shared.errors import AppError


def get_order_detail(
    db: Session,
    order_id: UUID,
    *,
    viewer_roles: set[str],
    viewer_id: UUID,
) -> dict:
    row = db.execute(
        text(
            """
            SELECT o.id, o.external_order_id, o.status, o.has_life_saving,
                   o.placed_at, o.delivered_at, o.store_id, o.customer_id,
                   s.code AS store_code, s.name AS store_name,
                   u.full_name AS customer_name, u.phone_e164, u.email
            FROM orders o
            JOIN stores s ON s.id = o.store_id
            JOIN users u ON u.id = o.customer_id
            WHERE o.id = :id
            """
        ),
        {"id": order_id},
    ).mappings().fetchone()
    if row is None:
        raise AppError("ORDER_NOT_FOUND", "Order not found", 404)

    if "store_operator" in viewer_roles and "admin" not in viewer_roles and "medical_support" not in viewer_roles:
        allowed = db.execute(
            text("SELECT 1 FROM store_staff WHERE user_id = :u AND store_id = :s"),
            {"u": viewer_id, "s": row["store_id"]},
        ).scalar_one_or_none()
        if not allowed:
            raise AppError("FORBIDDEN", "You do not have permission for this action", 403)

    items = db.execute(
        text(
            """
            SELECT m.sku, m.name, oi.qty, oi.price_paise
            FROM order_items oi
            JOIN medicines m ON m.id = oi.medicine_id
            WHERE oi.order_id = :id
            """
        ),
        {"id": order_id},
    ).mappings().all()
    call_id = db.execute(
        text("SELECT id FROM calls WHERE order_id = :id ORDER BY created_at DESC LIMIT 1"),
        {"id": order_id},
    ).scalar_one_or_none()
    return {
        "order_id": str(row["id"]),
        "order_no": row["external_order_id"],
        "status": row["status"],
        "has_life_saving": row["has_life_saving"],
        "placed_at": row["placed_at"].isoformat() if row["placed_at"] else None,
        "delivered_at": row["delivered_at"].isoformat() if row["delivered_at"] else None,
        "store": {"code": row["store_code"], "name": row["store_name"]},
        "customer": {
            "name": row["customer_name"],
            "phone_e164": row["phone_e164"],
            "email": row["email"],
        },
        "items": [
            {
                "sku": i["sku"],
                "name": i["name"],
                "qty": i["qty"],
                "price_paise": int(i["price_paise"]),
            }
            for i in items
        ],
        "call_id": str(call_id) if call_id else None,
    }
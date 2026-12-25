from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.shared.errors import AppError


def operator_store_ids(db: Session, user_id: UUID) -> list[UUID]:
    rows = db.execute(
        text("SELECT store_id FROM store_staff WHERE user_id = :u"),
        {"u": user_id},
    ).scalars().all()
    return list(rows)


def list_store_orders(db: Session, store_ids: list[UUID]) -> list[dict]:
    if not store_ids:
        return []
    rows = db.execute(
        text(
            """
            SELECT o.id, o.external_order_id AS order_no, o.status, o.placed_at,
                   u.full_name AS customer_name, o.has_life_saving,
                   s.code AS store_code,
                   (SELECT COALESCE(SUM(oi.qty), 0) FROM order_items oi
                    WHERE oi.order_id = o.id) AS item_count
            FROM orders o
            JOIN users u ON u.id = o.customer_id
            JOIN stores s ON s.id = o.store_id
            WHERE o.store_id = ANY(:stores)
              AND o.status IN ('placed', 'packed', 'out_for_delivery')
            ORDER BY o.placed_at DESC NULLS LAST
            """
        ),
        {"stores": store_ids},
    ).mappings().all()
    return [
        {
            "order_id": str(r["id"]),
            "order_no": r["order_no"],
            "status": r["status"],
            "customer_name": r["customer_name"],
            "has_life_saving": bool(r["has_life_saving"]),
            "item_count": int(r["item_count"]),
            "store_code": r["store_code"],
            "placed_at": r["placed_at"].isoformat() if r["placed_at"] else None,
        }
        for r in rows
    ]


def update_store_order_status(
    db: Session,
    *,
    order_id: UUID,
    store_ids: list[UUID],
    new_status: str,
) -> dict:
    if new_status not in ("packed", "handed_to_rider"):
        raise AppError("VALIDATION_ERROR", "status must be packed or handed_to_rider", 422)
    row = db.execute(
        text(
            """
            SELECT id, status, store_id, external_order_id
            FROM orders
            WHERE id = :id AND store_id = ANY(:stores)
            FOR UPDATE
            """
        ),
        {"id": order_id, "stores": store_ids},
    ).mappings().fetchone()
    if row is None:
        raise AppError("ORDER_NOT_FOUND", "Order not found for your store", 404)
    if new_status == "packed" and row["status"] == "placed":
        db.execute(
            text("UPDATE orders SET status = 'packed', updated_at = now() WHERE id = :id"),
            {"id": order_id},
        )
        return {"status": "packed"}
    if new_status == "handed_to_rider" and row["status"] in ("packed", "placed"):
        db.execute(
            text("UPDATE orders SET status = 'out_for_delivery', updated_at = now() WHERE id = :id"),
            {"id": order_id},
        )
        rider_id = db.execute(
            text(
                """
                SELECT u.id FROM users u
                JOIN user_roles ur ON ur.user_id = u.id
                JOIN roles r ON r.id = ur.role_id AND r.code = 'rider'
                ORDER BY u.email
                LIMIT 1
                """
            )
        ).scalar_one()
        exists = db.execute(
            text("SELECT 1 FROM deliveries WHERE order_id = :oid"),
            {"oid": order_id},
        ).scalar_one_or_none()
        if not exists:
            db.execute(
                text(
                    """
                    INSERT INTO deliveries (order_id, rider_id, status)
                    VALUES (:oid, :rid, 'assigned')
                    """
                ),
                {"oid": order_id, "rid": rider_id},
            )
        return {"status": "out_for_delivery"}
    raise AppError("INVALID_TRANSITION", f"Cannot set {new_status} from {row['status']}", 409)
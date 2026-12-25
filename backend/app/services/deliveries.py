from __future__ import annotations

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.alerts import emit_dashboard_event, log_order_delivered
from app.shared.errors import AppError

def list_rider_deliveries(db: Session, rider_id: UUID) -> list[dict]:
    rows = db.execute(
        text(
            """
            SELECT d.id, d.status, d.order_id, o.external_order_id AS order_no,
                   o.status AS order_status, o.has_life_saving,
                   ar.name AS area_name, s.code AS store_code
            FROM deliveries d
            JOIN orders o ON o.id = d.order_id
            JOIN stores s ON s.id = o.store_id
            JOIN addresses ad ON ad.id = o.address_id
            JOIN areas ar ON ar.id = ad.area_id
            WHERE d.rider_id = :rid
            ORDER BY d.created_at DESC
            """
        ),
        {"rid": rider_id},
    ).mappings().all()
    return [
        {
            "delivery_id": str(r["id"]),
            "status": r["status"],
            "order_id": str(r["order_id"]),
            "order_no": r["order_no"],
            "order_status": r["order_status"],
            "has_life_saving": bool(r["has_life_saving"]),
            "area_name": r["area_name"],
            "store_code": r["store_code"],
        }
        for r in rows
    ]


def update_delivery_status(
    db: Session,
    *,
    delivery_id: UUID,
    rider_id: UUID,
    new_status: str,
) -> dict:
    if new_status not in ("picked_up", "delivered"):
        raise AppError("VALIDATION_ERROR", "status must be picked_up or delivered", 422)
    row = db.execute(
        text(
            """
            SELECT d.id, d.status, d.order_id, o.external_order_id, o.status AS order_status
            FROM deliveries d
            JOIN orders o ON o.id = d.order_id
            WHERE d.id = :id AND d.rider_id = :rid
            FOR UPDATE OF d
            """
        ),
        {"id": delivery_id, "rid": rider_id},
    ).mappings().fetchone()
    if row is None:
        raise AppError("DELIVERY_NOT_FOUND", "Delivery not found", 404)
    if new_status == "picked_up" and row["status"] == "assigned":
        db.execute(
            text(
                """
                UPDATE deliveries SET status = 'picked_up', picked_up_at = now(), updated_at = now()
                WHERE id = :id
                """
            ),
            {"id": delivery_id},
        )
        db.execute(
            text(
                """
                UPDATE orders SET status = 'out_for_delivery', updated_at = now()
                WHERE id = :oid AND status = 'packed'
                """
            ),
            {"oid": row["order_id"]},
        )
        return {"status": "picked_up"}
    if new_status == "delivered" and row["status"] == "delivered":
        raise AppError("INVALID_TRANSITION", "Delivery is already marked delivered", 409)
    if new_status == "delivered" and row["status"] in ("assigned", "picked_up"):
        db.execute(
            text(
                """
                UPDATE deliveries SET status = 'delivered', delivered_at = now(), updated_at = now()
                WHERE id = :id
                """
            ),
            {"id": delivery_id},
        )
        db.execute(
            text(
                """
                UPDATE orders
                SET status = 'delivered', alert_status = 'CALL_NOW',
                    delivered_at = now(), updated_at = now()
                WHERE id = :oid
                """
            ),
            {"oid": row["order_id"]},
        )
        existing_call = db.execute(
            text("SELECT id FROM calls WHERE order_id = :oid"),
            {"oid": row["order_id"]},
        ).scalar_one_or_none()
        if existing_call is None:
            db.execute(
                text("INSERT INTO calls (order_id, status) VALUES (:oid, 'PENDING')"),
                {"oid": row["order_id"]},
            )
        log_order_delivered(row["external_order_id"], str(rider_id))
        emit_dashboard_event(
            db,
            "alert.updated",
            {"order_no": row["external_order_id"], "alert_status": "CALL_NOW"},
        )
        return {"status": "delivered"}
    raise AppError("INVALID_TRANSITION", f"Cannot move delivery from {row['status']} to {new_status}", 409)
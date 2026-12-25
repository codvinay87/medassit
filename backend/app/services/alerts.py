from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import log_event

logger = logging.getLogger("medassist")


def emit_dashboard_event(db: Session, event_type: str, payload: dict[str, Any]) -> int:
    row = db.execute(
        text(
            """
            INSERT INTO dashboard_events (event_type, payload)
            VALUES (:etype, CAST(:payload AS jsonb))
            RETURNING id
            """
        ),
        {"etype": event_type, "payload": json.dumps(payload)},
    ).scalar_one()
    db.execute(
        text("SELECT pg_notify('dashboard_events', :pid)"),
        {"pid": str(row)},
    )
    return int(row)


def list_alerts_for_dashboard(db: Session, statuses: list[str]) -> list[dict[str, Any]]:
    if not statuses:
        return []
    rows = db.execute(
        text(
            """
            SELECT
              o.id AS order_id,
              o.external_order_id AS order_no,
              o.alert_status,
              o.status AS delivery_status,
              o.placed_at,
              o.has_life_saving,
              u.full_name AS customer_name,
              u.phone_e164,
              a.line1 AS address_line,
              a.pincode,
              COALESCE(
                json_agg(
                  json_build_object(
                    'name', m.name,
                    'sku', m.sku,
                    'qty', oi.qty
                  )
                ) FILTER (WHERE oi.id IS NOT NULL),
                '[]'::json
              ) AS medicines
            FROM orders o
            JOIN users u ON u.id = o.customer_id
            JOIN addresses a ON a.id = o.address_id
            LEFT JOIN order_items oi ON oi.order_id = o.id
            LEFT JOIN medicines m ON m.id = oi.medicine_id
            WHERE o.has_life_saving = true
              AND o.alert_status = ANY(:statuses)
            GROUP BY o.id, u.full_name, u.phone_e164, a.line1, a.pincode
            ORDER BY o.placed_at DESC NULLS LAST
            """
        ),
        {"statuses": statuses},
    ).mappings().all()
    items: list[dict[str, Any]] = []
    for row in rows:
        meds = row["medicines"]
        if isinstance(meds, str):
            meds = json.loads(meds)
        items.append(
            {
                "order_id": str(row["order_id"]),
                "order_no": row["order_no"],
                "alert_status": row["alert_status"],
                "delivery_status": row["delivery_status"],
                "placed_at": row["placed_at"].isoformat() if row["placed_at"] else None,
                "customer": {
                    "name": row["customer_name"],
                    "phone_e164": row["phone_e164"],
                    "address": f"{row['address_line']} {row['pincode']}",
                },
                "medicines": meds,
            }
        )
    return items


def log_life_saving_detected(order_no: str, medicine_name: str) -> None:
    log_event(
        logger,
        logging.INFO,
        "LIFE_SAVING_DETECTED",
        f"Order {order_no} contains a life-saving medicine ({medicine_name})",
    )


def log_alert_sent(order_no: str, dashboard_event_id: int) -> None:
    log_event(
        logger,
        logging.INFO,
        "ALERT_SENT",
        f"Medical support alerted live about order {order_no} (dashboard event {dashboard_event_id})",
    )


def log_order_delivered(order_no: str, rider_id: str) -> None:
    log_event(
        logger,
        logging.INFO,
        "ORDER_DELIVERED",
        f"Order {order_no} delivered by {rider_id}; call task created",
    )
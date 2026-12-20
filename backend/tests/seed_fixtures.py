"""Minimal rows for pytest on a freshly migrated+seeded medassist_test DB."""

from __future__ import annotations

import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session


def ensure_ticket_without_symptoms(db: Session):
    tid = db.execute(
        text(
            """
            SELECT t.id FROM tickets t
            WHERE NOT EXISTS (SELECT 1 FROM symptom_logs s WHERE s.ticket_id = t.id)
            LIMIT 1
            """
        )
    ).scalar_one_or_none()
    if tid is not None:
        return tid
    order_id = db.execute(text("SELECT id FROM orders ORDER BY placed_at DESC NULLS LAST LIMIT 1")).scalar_one()
    ticket_no = db.execute(
        text("SELECT 'TKT-' || to_char(nextval('ticket_no_seq'), 'FM000000')")
    ).scalar_one()
    tid = db.execute(
        text(
            """
            INSERT INTO tickets (ticket_no, order_id, type, status, source, opened_at)
            VALUES (:no, :oid, 'CALLBACK', 'OPEN', 'dashboard', now())
            RETURNING id
            """
        ),
        {"no": ticket_no, "oid": order_id},
    ).scalar_one()
    db.commit()
    return tid


def ensure_life_saving_order_id(db: Session):
    ext = f"BLK-RAG-{uuid.uuid4().hex[:8].upper()}"
    order_id = db.execute(
        text(
            """
            INSERT INTO orders (
              external_order_id, customer_id, store_id, address_id,
              status, has_life_saving, alert_status, placed_at
            )
            SELECT :ext, u.id, s.id, a.id,
              'delivered', true, 'CALL_NOW', now()
            FROM users u
            JOIN addresses a ON a.user_id = u.id
            CROSS JOIN stores s
            WHERE u.email = 'customer1@no-email.invalid' AND s.code = 'DS-SAKET-01'
            LIMIT 1
            RETURNING id
            """
        ),
        {"ext": ext},
    ).scalar_one()
    med_id = db.execute(
        text("SELECT id FROM medicines WHERE sku = 'INS-GLA-100' LIMIT 1")
    ).scalar_one()
    db.execute(
        text(
            """
            INSERT INTO order_items (order_id, medicine_id, qty, price_paise)
            VALUES (:oid, :mid, 1, 89900)
            """
        ),
        {"oid": order_id, "mid": med_id},
    )
    db.commit()
    return order_id


def ensure_order_without_open_checkin_ticket(db: Session) -> str:
    row = db.execute(
        text(
            """
            SELECT o.external_order_id FROM orders o
            WHERE NOT EXISTS (
              SELECT 1 FROM tickets t
              WHERE t.order_id = o.id AND t.type = 'CHECKIN'
                AND t.status NOT IN ('CLOSED', 'CANCELLED')
            )
            ORDER BY o.placed_at DESC NULLS LAST, o.created_at DESC
            LIMIT 1
            """
        )
    ).fetchone()
    if row is not None:
        return row[0]
    ext = f"BLK-MCP-{uuid.uuid4().hex[:8].upper()}"
    db.execute(
        text(
            """
            INSERT INTO orders (
              external_order_id, customer_id, store_id, address_id,
              status, has_life_saving, alert_status, placed_at
            )
            SELECT :ext, u.id, s.id, a.id,
              'delivered', false, 'NONE', now()
            FROM users u
            JOIN addresses a ON a.user_id = u.id
            CROSS JOIN stores s
            WHERE u.email = 'customer1@no-email.invalid' AND s.code = 'DS-SAKET-01'
            LIMIT 1
            """
        ),
        {"ext": ext},
    )
    db.commit()
    return ext


def ensure_open_ticket_id(db: Session):
    tid = db.execute(
        text(
            "SELECT id FROM tickets WHERE status NOT IN ('CLOSED', 'CANCELLED') ORDER BY opened_at DESC LIMIT 1"
        )
    ).scalar_one_or_none()
    if tid is not None:
        return tid
    return ensure_ticket_without_symptoms(db)
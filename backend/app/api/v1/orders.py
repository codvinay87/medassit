from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_db
from app.rag.search import list_medicine_chunks, search_docs
from app.services.orders_read import get_order_detail
from app.shared.deps import CurrentUser, require_roles
from app.shared.errors import AppError

router = APIRouter(prefix="/orders", tags=["orders"])

GENERAL_STEPS = [
    "Introduce yourself as medical support calling about a recent order.",
    "Confirm you are speaking to the person who placed the order.",
    "Ask how the patient is feeling and whether medicine is for them.",
    "If they describe an emergency, explain they should call 112 and use Book ambulance if needed.",
    "Walk through medicine pointers below and ask them to repeat the key step.",
    "Tell them they will get a check-in message in 30 minutes.",
]
DISCLAIMER = "Demo only. Pointers come from public labels; not medical advice."


@router.get("/{order_id}")
def get_order(
    order_id: UUID,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("medical_support", "admin", "store_operator")),
):
    return get_order_detail(
        db,
        order_id,
        viewer_roles=set(user.roles),
        viewer_id=user.id,
    )


@router.get("/{order_id}/call-script")
def call_script(
    order_id: UUID,
    db: Session = Depends(get_db),
    _user=Depends(require_roles("medical_support")),
):
    row = db.execute(
        text(
            """
            SELECT o.external_order_id, u.full_name, u.phone_e164, a.line1, a.pincode
            FROM orders o
            JOIN users u ON u.id = o.customer_id
            JOIN addresses a ON a.id = o.address_id
            WHERE o.id = :id
            """
        ),
        {"id": order_id},
    ).mappings().fetchone()
    if row is None:
        raise AppError("ORDER_NOT_FOUND", "Order not found", 404)

    items = db.execute(
        text(
            """
            SELECT m.id AS medicine_id, m.sku, m.name
            FROM order_items oi
            JOIN medicines m ON m.id = oi.medicine_id
            WHERE oi.order_id = :id
            """
        ),
        {"id": order_id},
    ).mappings().all()

    medicines_out = []
    topic_queries = ("storage", "dosage administration", "warnings side effects")
    for item in items:
        pointers: list[dict] = []
        seen_sections: set[str] = set()
        for topic in topic_queries:
            for hit in search_docs(
                db,
                query=f"{item['name']} {topic}",
                medicine_id=item["medicine_id"],
                k=3,
            ):
                sec = hit.get("section") or hit["text"][:48]
                if sec in seen_sections:
                    continue
                seen_sections.add(sec)
                pointers.append(hit)
                if len(pointers) >= 3:
                    break
            if len(pointers) >= 3:
                break
        if len(pointers) < 3:
            for hit in search_docs(db, query=item["name"], medicine_id=item["medicine_id"], k=10):
                sec = hit.get("section") or hit["text"][:48]
                if sec in seen_sections:
                    continue
                seen_sections.add(sec)
                pointers.append(hit)
                if len(pointers) >= 3:
                    break
        if len(pointers) < 3:
            for hit in list_medicine_chunks(db, item["medicine_id"], k=10):
                sec = hit.get("section") or hit["text"][:48]
                if sec in seen_sections:
                    continue
                seen_sections.add(sec)
                pointers.append(hit)
                if len(pointers) >= 3:
                    break
        medicines_out.append(
            {
                "medicine_id": str(item["medicine_id"]),
                "name": item["name"],
                "pointers": [
                    {
                        "text": p["text"],
                        "source_title": p["source_title"],
                        "section": p["section"],
                        "url": p["url"],
                        "score": p["score"],
                    }
                    for p in pointers[:3]
                ],
            }
        )

    return {
        "order_no": row["external_order_id"],
        "customer": {
            "name": row["full_name"],
            "phone_e164": row["phone_e164"],
            "address": f"{row['line1']} {row['pincode']}",
        },
        "general_steps": GENERAL_STEPS,
        "medicines": medicines_out,
        "disclaimer": DISCLAIMER,
    }
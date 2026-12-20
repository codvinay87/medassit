from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_db
from app.services.wallet import get_wallet_snapshot, list_customer_orders, place_customer_order
from app.shared.deps import CurrentUser, require_roles

router = APIRouter(tags=["shop"])


class OrderLine(BaseModel):
    sku: str = Field(min_length=1)
    qty: int = Field(ge=1)


class PlaceOrderBody(BaseModel):
    store_code: str = Field(min_length=1)
    items: list[OrderLine] = Field(min_length=1)


@router.get("/catalog")
def catalog(
    db: Session = Depends(get_db),
    _user: CurrentUser = Depends(require_roles("customer")),
):
    rows = db.execute(
        text(
            """
            SELECT sku, name, generic_name, form, strength, is_life_saving, price_paise
            FROM medicines
            ORDER BY sku
            """
        )
    ).mappings().all()
    return {
        "items": [
            {
                "sku": r["sku"],
                "name": r["name"],
                "generic_name": r["generic_name"],
                "form": r["form"],
                "strength": r["strength"],
                "is_life_saving": r["is_life_saving"],
                "price_paise": int(r["price_paise"]),
            }
            for r in rows
        ]
    }


@router.post("/orders")
def place_order(
    body: PlaceOrderBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("customer")),
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
):
    result = place_customer_order(
        db,
        customer_id=user.id,
        store_code=body.store_code,
        items=[line.model_dump() for line in body.items],
        idempotency_key=idempotency_key,
    )
    db.commit()
    return result


@router.get("/me/wallet")
def my_wallet(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("customer")),
):
    return get_wallet_snapshot(db, user.id)


@router.get("/me/orders")
def my_orders(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("customer")),
):
    return {"orders": list_customer_orders(db, user.id)}
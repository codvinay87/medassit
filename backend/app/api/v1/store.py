from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.services.store_ops import list_store_orders, operator_store_ids, update_store_order_status
from app.shared.deps import CurrentUser, require_roles
from app.shared.errors import AppError

router = APIRouter(prefix="/store", tags=["store"])


class StoreOrderStatusBody(BaseModel):
    status: str = Field(pattern="^(packed|handed_to_rider)$")


@router.get("/orders")
def store_orders(
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("store_operator")),
):
    store_ids = operator_store_ids(db, user.id)
    return {"orders": list_store_orders(db, store_ids)}


@router.post("/orders/{order_id}/status")
def store_order_status(
    order_id: UUID,
    body: StoreOrderStatusBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("store_operator")),
):
    store_ids = operator_store_ids(db, user.id)
    if not store_ids:
        raise AppError("FORBIDDEN", "Not linked to a store", 403)
    result = update_store_order_status(
        db,
        order_id=order_id,
        store_ids=store_ids,
        new_status=body.status,
    )
    db.commit()
    return result
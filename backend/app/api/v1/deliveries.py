from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.services.deliveries import list_rider_deliveries, update_delivery_status
from app.shared.deps import CurrentUser, require_roles

router = APIRouter(prefix="/deliveries", tags=["deliveries"])


class DeliveryStatusBody(BaseModel):
    status: str = Field(pattern="^(picked_up|delivered)$")


@router.get("")
def list_deliveries(
    mine: bool = True,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("rider")),
):
    if not mine:
        return {"deliveries": []}
    return {"deliveries": list_rider_deliveries(db, user.id)}


@router.post("/{delivery_id}/status")
def set_delivery_status(
    delivery_id: UUID,
    body: DeliveryStatusBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("rider")),
):
    result = update_delivery_status(
        db,
        delivery_id=delivery_id,
        rider_id=user.id,
        new_status=body.status,
    )
    db.commit()
    return result
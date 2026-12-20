from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.services import ambulance as ambulance_service
from app.shared.deps import CurrentUser, require_roles

router = APIRouter(tags=["ambulance"])


@router.post("/tickets/{ticket_id}/ambulance-requests")
def book_ambulance(
    ticket_id: UUID,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("medical_support")),
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
):
    result = ambulance_service.book_ambulance(
        db,
        ticket_id,
        agent_id=user.id,
        agent_email=user.email,
        idempotency_key=idempotency_key,
    )
    db.commit()
    return result


@router.get("/ambulance-requests")
def list_ambulance_requests(
    mine: bool = Query(default=False),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("ambulance_driver")),
):
    if not mine:
        return {"items": []}
    items = ambulance_service.list_driver_requests(db, user.id)
    return {"items": items}


class AmbulanceStatusBody(BaseModel):
    status: str = Field(pattern="^(en_route|handed_over|cancelled)$")


@router.post("/ambulance-requests/{request_id}/status")
def ambulance_status(
    request_id: UUID,
    body: AmbulanceStatusBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("ambulance_driver")),
):
    result = ambulance_service.update_request_status(
        db,
        request_id,
        user.id,
        new_status=body.status,
    )
    db.commit()
    return result
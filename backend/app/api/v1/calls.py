from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.services import calls as call_service
from app.shared.deps import CurrentUser, require_roles

router = APIRouter(prefix="/calls", tags=["calls"])


class CallCompleteBody(BaseModel):
    outcome: str = Field(pattern="^(reached_ok|reached_concern|not_reachable)$")
    symptom_ids: list[UUID] | None = None
    notes: str | None = None


@router.post("/{call_id}/start")
def start_call(
    call_id: UUID,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("medical_support")),
):
    ticket_id = call_service.start_call(db, call_id, user.id)
    db.commit()
    return {"ticket_id": str(ticket_id)}


@router.post("/{call_id}/complete")
def complete_call(
    call_id: UUID,
    body: CallCompleteBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("medical_support")),
):
    result = call_service.complete_call(
        db,
        call_id,
        user.id,
        outcome=body.outcome,
        symptom_ids=body.symptom_ids,
        notes=body.notes,
    )
    db.commit()
    return result
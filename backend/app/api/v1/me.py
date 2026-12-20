from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_db
from app.shared.deps import CurrentUser, get_current_user
from app.shared.errors import AppError

router = APIRouter(tags=["me"])


class MeResponse(BaseModel):
    id: UUID
    email: str | None
    full_name: str
    roles: list[str]


@router.get("/me", response_model=MeResponse)
def get_me(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeResponse:
    row = db.execute(
        text("SELECT full_name, email FROM users WHERE id = :id"),
        {"id": user.id},
    ).fetchone()
    if row is None:
        raise AppError("UNAUTHORIZED", "User not found", 401)
    return MeResponse(id=user.id, email=row.email, full_name=row.full_name, roles=user.roles)
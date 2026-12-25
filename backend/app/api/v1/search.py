from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.rag.search import search_docs
from app.shared.deps import require_roles

router = APIRouter(tags=["search"])


@router.get("/search-docs")
def search(
    q: str = Query(..., min_length=1),
    medicine_id: UUID | None = None,
    k: int = Query(default=5, ge=1, le=20),
    db: Session = Depends(get_db),
    _user=Depends(require_roles("medical_support", "admin")),
):
    return {"items": search_docs(db, query=q, medicine_id=medicine_id, k=k)}
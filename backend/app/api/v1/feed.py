from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends

from app.services import feed as feed_service
from app.shared.deps import require_roles
from app.shared.errors import AppError

router = APIRouter(prefix="/feed", tags=["feed"])

FeedTab = Literal["trending", "new", "saved"]


@router.get("")
def list_feed(
    tab: FeedTab = "trending",
    user=Depends(require_roles("customer")),
):
    from app.supabase_db import get_supabase_engine

    if get_supabase_engine() is None:
        raise AppError(
            "FEED_NOT_CONFIGURED",
            "Serendy feed is not wired until SUPABASE_DB_URL is configured",
            503,
        )
    try:
        items = feed_service.list_feed_items(str(user.id), tab)
    except RuntimeError as exc:
        raise AppError("FEED_NOT_CONFIGURED", str(exc), 503) from exc
    return {"tab": tab, "items": items}


@router.post("/items/{item_id}/save")
def save_feed_item(item_id: str, user=Depends(require_roles("customer"))):
    from app.supabase_db import get_supabase_engine

    if get_supabase_engine() is None:
        raise AppError("FEED_NOT_CONFIGURED", "SUPABASE_DB_URL is not configured", 503)
    feed_service.save_item(str(user.id), item_id)
    return {"saved": True, "item_id": item_id}


@router.delete("/items/{item_id}/save")
def unsave_feed_item(item_id: str, user=Depends(require_roles("customer"))):
    from app.supabase_db import get_supabase_engine

    if get_supabase_engine() is None:
        raise AppError("FEED_NOT_CONFIGURED", "SUPABASE_DB_URL is not configured", 503)
    feed_service.unsave_item(str(user.id), item_id)
    return {"saved": False, "item_id": item_id}
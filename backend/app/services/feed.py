from __future__ import annotations

from typing import Any, Literal

from sqlalchemy import text

from app.supabase_db import supabase_user_connection

FeedTab = Literal["trending", "new", "saved"]


def _order_clause(tab: FeedTab) -> str:
    if tab == "new":
        return "f.created_at DESC"
    if tab == "saved":
        return "f.created_at DESC"
    return "f.rating DESC NULLS LAST, f.created_at DESC"


def list_feed_items(user_id: str, tab: FeedTab = "trending") -> list[dict[str, Any]]:
    order = _order_clause(tab)
    if tab == "saved":
        sql = f"""
            SELECT f.*, true AS saved
            FROM public.area_feed f
            INNER JOIN public.saves s ON s.item_id = f.item_id AND s.user_id = :uid
            ORDER BY {order}
            LIMIT 100
        """
        params = {"uid": user_id}
    else:
        sql = f"""
            SELECT f.*,
              EXISTS (
                SELECT 1 FROM public.saves s
                WHERE s.item_id = f.item_id AND s.user_id = :uid
              ) AS saved
            FROM public.area_feed f
            ORDER BY {order}
            LIMIT 100
        """
        params = {"uid": user_id}

    with supabase_user_connection(user_id) as conn:
        rows = conn.execute(text(sql), params).mappings().all()
    out: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item["saved"] = bool(item.get("saved"))
        if item.get("is_anonymous"):
            item.pop("author_id", None)
        out.append(item)
    return out


def save_item(user_id: str, item_id: str) -> None:
    with supabase_user_connection(user_id) as conn:
        conn.execute(
            text(
                """
                INSERT INTO public.saves (user_id, item_id)
                VALUES (:uid, :item)
                ON CONFLICT (user_id, item_id) DO NOTHING
                """
            ),
            {"uid": user_id, "item": item_id},
        )


def unsave_item(user_id: str, item_id: str) -> None:
    with supabase_user_connection(user_id) as conn:
        conn.execute(
            text("DELETE FROM public.saves WHERE user_id = :uid AND item_id = :item"),
            {"uid": user_id, "item": item_id},
        )
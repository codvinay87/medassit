from __future__ import annotations

import json
from collections.abc import Generator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection, Engine

from app.config import get_settings


@lru_cache
def get_supabase_engine() -> Engine | None:
    url = get_settings().supabase_db_url
    if not url:
        return None
    return create_engine(url, pool_pre_ping=True)


@contextmanager
def supabase_user_connection(user_id: str) -> Generator[Connection, None, None]:
    """Open Serendy DB as serendy_app with per-transaction JWT claims (R-108)."""
    engine = get_supabase_engine()
    if engine is None:
        raise RuntimeError("SUPABASE_DB_URL is not configured")
    claims = json.dumps({"sub": str(user_id), "role": "authenticated"})
    with engine.connect() as conn:
        with conn.begin():
            # Third arg true = transaction-local (SET LOCAL semantics); required on pooled connections (R-108).
            conn.execute(
                text("SELECT set_config('request.jwt.claims', :claims, true)"),
                {"claims": claims},
            )
            conn.execute(
                text("SELECT set_config('app.user_id', :uid, true)"),
                {"uid": str(user_id)},
            )
            conn.execute(text("SET LOCAL ROLE authenticated"))
            yield conn
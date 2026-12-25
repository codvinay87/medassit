from __future__ import annotations

import os
from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker


@lru_cache
def get_mcp_database_url() -> str:
    url = os.environ.get("MCP_DATABASE_URL")
    if not url:
        raise RuntimeError("MCP_DATABASE_URL is not set")
    return url


def mcp_session_factory() -> sessionmaker[Session]:
    engine = create_engine(get_mcp_database_url(), pool_pre_ping=True)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False)


def mcp_session() -> Session:
    return mcp_session_factory()()
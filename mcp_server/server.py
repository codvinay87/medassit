#!/usr/bin/env python3
"""MedAssist MCP server — stdio transport, MCP_DATABASE_URL only."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from mcp.server.fastmcp import FastMCP

from app.config import get_settings
from app.mcp.tool_errors import ToolRejected
from app.shared.ai.factory import validate_ai_providers
from app.mcp.tool_impl import (
    create_automation_ticket_impl,
    get_task_cost_impl,
    list_tasks_impl,
    search_docs_impl,
)
from app.shared.mcp_logging import (
    configure_mcp_logging,
    mcp_tool_done,
    mcp_tool_rejected,
    mcp_tool_start,
)

logger = configure_mcp_logging()
validate_ai_providers(get_settings())
mcp = FastMCP("MedAssist")


def _run_tool(name: str, fn, detail: str = ""):
    start = mcp_tool_start(logger, name, detail)
    try:
        out = fn()
        mcp_tool_done(logger, name, start)
        return out
    except ToolRejected as exc:
        mcp_tool_rejected(logger, name, reason=exc.reason, status=exc.status)
        raise


@mcp.tool()
def list_tasks(
    date: str | None = None,
    status: list[str] | None = None,
    assigned_to: str | None = None,
    limit: int = 20,
) -> dict:
    """List medical-support tickets for a day (PLAN §4.5)."""
    detail = f"date {date or 'today'}, limit {limit}"
    return _run_tool(
        "list_tasks",
        lambda: list_tasks_impl(date=date, status=status, assigned_to=assigned_to, limit=limit),
        detail,
    )


@mcp.tool()
def get_task_cost(ticket_no: str) -> dict:
    """Cost breakdown for one ticket by ticket_no."""
    return _run_tool(
        "get_task_cost",
        lambda: get_task_cost_impl(ticket_no),
        f"ticket_no {ticket_no}",
    )


@mcp.tool()
def create_automation_ticket(
    order_no: str,
    type: str,
    reason: str,
    wait_minutes: int = 30,
    idempotency_key: str | None = None,
) -> dict:
    """Open an automation ticket (CHECKIN, CALLBACK, AMBULANCE)."""
    return _run_tool(
        "create_automation_ticket",
        lambda: create_automation_ticket_impl(
            order_no=order_no,
            ticket_type=type,
            reason=reason,
            wait_minutes=wait_minutes,
            idempotency_key=idempotency_key,
        ),
        f"order {order_no} type {type}",
    )


@mcp.tool()
def search_docs(query: str, medicine: str | None = None, k: int = 5) -> dict:
    """Search the public medicine doc library with citations."""
    return _run_tool(
        "search_docs",
        lambda: search_docs_impl(query=query, medicine=medicine, k=k),
        f"query {query[:32]!r}",
    )


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
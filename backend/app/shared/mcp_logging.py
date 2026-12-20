"""MCP stdio logging — stderr only (stdout is the MCP wire protocol)."""

from __future__ import annotations

import logging
import sys
import time
import uuid
from contextvars import ContextVar

request_id_ctx: ContextVar[str] = ContextVar("mcp_request_id", default="-")

_CONFIGURED = False


def configure_mcp_logging(level: int = logging.INFO) -> logging.Logger:
    global _CONFIGURED
    logger = logging.getLogger("medassist.mcp")
    if _CONFIGURED:
        return logger
    logger.handlers.clear()
    logger.setLevel(level)
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)-5s %(message)s", datefmt="%H:%M:%S")
    )
    logger.addHandler(handler)
    logger.propagate = False
    _CONFIGURED = True
    return logger


def mcp_tool_start(logger: logging.Logger, tool: str, detail: str = "") -> float:
    rid = uuid.uuid4().hex[:12]
    request_id_ctx.set(rid)
    msg = f"MCP_TOOL_CALLED: {tool}"
    if detail:
        msg = f"{msg} ({detail})"
    msg = f"{msg} req={rid}"
    logger.info(msg)
    return time.perf_counter()


def mcp_tool_done(logger: logging.Logger, tool: str, start: float, detail: str = "") -> None:
    ms = int((time.perf_counter() - start) * 1000)
    msg = f"MCP_TOOL_DONE: {tool} finished in {ms} ms"
    if detail:
        msg = f"{msg} ({detail})"
    logger.info(msg)


def mcp_tool_rejected(logger: logging.Logger, tool: str, *, reason: str, status: int) -> None:
    logger.warning(
        f"MCP_TOOL_REJECTED: {tool} rejected: reason={reason!r} status={status} req={request_id_ctx.get()}"
    )
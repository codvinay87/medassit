from __future__ import annotations

import json
import logging
import sys
from contextvars import ContextVar
from datetime import datetime
from zoneinfo import ZoneInfo

from app.config import get_settings

IST = ZoneInfo("Asia/Kolkata")

request_id_ctx: ContextVar[str | None] = ContextVar("request_id", default=None)
user_ctx: ContextVar[str | None] = ContextVar("user", default=None)
ticket_ctx: ContextVar[str | None] = ContextVar("ticket", default=None)


class MedAssistLogFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_ctx.get() or "-"
        record.user_id = user_ctx.get() or "-"
        record.ticket_id = ticket_ctx.get() or "-"
        return True


def _ist_time() -> str:
    return datetime.now(IST).strftime("%H:%M:%S")


def _ist_iso() -> str:
    return datetime.now(IST).isoformat()


class TextFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        event = getattr(record, "event", "LOG")
        extras = []
        if record.request_id != "-":
            extras.append(f"req={record.request_id}")
        if record.ticket_id != "-":
            extras.append(f"ticket={record.ticket_id}")
        if record.user_id != "-":
            extras.append(f"user={record.user_id}")
        bracket = f" [{' '.join(extras)}]" if extras else ""
        return f"{_ist_time()} {record.levelname:5}{bracket} {event}: {record.getMessage()}"


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "time": _ist_iso(),
            "level": record.levelname,
            "event": getattr(record, "event", "LOG"),
            "message": record.getMessage(),
            "request_id": record.request_id if record.request_id != "-" else None,
            "ticket_id": record.ticket_id if record.ticket_id != "-" else None,
            "user_id": record.user_id if record.user_id != "-" else None,
        }
        for key in ("role", "channel", "attempt", "reason", "status"):
            if hasattr(record, key):
                payload[key] = getattr(record, key)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging() -> None:
    settings = get_settings()
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    root = logging.getLogger("medassist")
    root.handlers.clear()
    root.setLevel(level)
    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(MedAssistLogFilter())
    if settings.log_format.lower() == "json":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(TextFormatter())
    root.addHandler(handler)


def get_logger(name: str = "medassist") -> logging.Logger:
    return logging.getLogger(name)


def log_event(
    logger: logging.Logger,
    level: int,
    event: str,
    message: str,
    **extra: object,
) -> None:
    logger.log(level, message, extra={"event": event, **extra})
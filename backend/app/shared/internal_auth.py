from __future__ import annotations

import hmac
import logging

from fastapi import Header, Request

from app.config import get_settings
from app.core.logging import log_event
from app.shared.errors import AppError

logger = logging.getLogger("medassist")


def verify_internal_token(
    request: Request,
    x_internal_token: str | None = Header(default=None, alias="X-Internal-Token"),
) -> None:
    expected = get_settings().internal_token
    if not x_internal_token or not hmac.compare_digest(x_internal_token, expected):
        log_event(
            logger,
            logging.WARNING,
            "WEBHOOK_REJECTED",
            'Internal call rejected: reason="missing or wrong X-Internal-Token" status=401',
            reason="missing or wrong X-Internal-Token",
            status=401,
        )
        raise AppError("WEBHOOK_REJECTED", "Missing or invalid internal token", 401)
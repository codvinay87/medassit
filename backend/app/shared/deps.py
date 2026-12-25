from __future__ import annotations

from uuid import UUID

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import user_ctx
from app.db import get_db
from app.shared.errors import AppError
from app.shared.security import decode_token, load_user_roles

bearer_scheme = HTTPBearer(auto_error=False)


class CurrentUser:
    def __init__(self, id: UUID, email: str | None, roles: list[str]) -> None:
        self.id = id
        self.email = email
        self.roles = roles

    def has_any_role(self, *codes: str) -> bool:
        return bool(set(self.roles) & set(codes))


def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> CurrentUser:
    if creds is None or creds.scheme.lower() != "bearer":
        raise AppError("UNAUTHORIZED", "Missing or invalid authorization", 401)
    try:
        payload = decode_token(creds.credentials)
    except jwt.InvalidTokenError as exc:
        raise AppError("UNAUTHORIZED", "Invalid token", 401) from exc

    if payload.get("typ") != "access":
        raise AppError("UNAUTHORIZED", "Access token required", 401)

    user_id = UUID(payload["sub"])
    row = db.execute(
        text("SELECT email, is_active FROM users WHERE id = :id"),
        {"id": user_id},
    ).fetchone()
    if row is None or not row.is_active:
        raise AppError("UNAUTHORIZED", "User not found or inactive", 401)

    roles = load_user_roles(db, user_id)
    email = row.email
    user_ctx.set(email or str(user_id))
    request.state.user = CurrentUser(user_id, email, roles)
    return request.state.user


def require_roles(*allowed: str):
    def _dep(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not user.has_any_role(*allowed):
            raise AppError("FORBIDDEN", "You do not have permission for this action", 403)
        return user

    return _dep
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from pwdlib import PasswordHash
from pwdlib.hashers.bcrypt import BcryptHasher
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings

password_hash = PasswordHash((BcryptHasher(),))
settings = get_settings()


def hash_password(plain: str) -> str:
    return password_hash.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return password_hash.verify(plain, hashed)


def _encode(payload: dict[str, Any], expires_minutes: int) -> str:
    now = datetime.now(UTC)
    payload = {
        **payload,
        "iat": now,
        "exp": now + timedelta(minutes=expires_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def create_access_token(user_id: UUID, email: str | None, roles: list[str]) -> str:
    return _encode(
        {"sub": str(user_id), "email": email, "roles": roles, "typ": "access"},
        settings.jwt_expires_minutes,
    )


def create_refresh_token(user_id: UUID, email: str | None) -> str:
    return _encode(
        {"sub": str(user_id), "email": email, "typ": "refresh"},
        settings.jwt_refresh_expires_minutes,
    )


def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])


def load_user_roles(db: Session, user_id: UUID) -> list[str]:
    rows = db.execute(
        text(
            """
            SELECT r.code FROM user_roles ur
            JOIN roles r ON r.id = ur.role_id
            WHERE ur.user_id = :uid
            ORDER BY r.code
            """
        ),
        {"uid": user_id},
    ).fetchall()
    return [row[0] for row in rows]
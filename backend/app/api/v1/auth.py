from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import log_event
from app.db import get_db
from app.shared.deps import CurrentUser
from app.shared.errors import AppError
from app.shared.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    load_user_roles,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])
logger = logging.getLogger("medassist")


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    row = db.execute(
        text(
            """
            SELECT id, email, full_name, password_hash, is_active
            FROM users WHERE lower(email::text) = lower(:email)
            """
        ),
        {"email": str(body.email)},
    ).fetchone()

    if row is None or not verify_password(body.password, row.password_hash) or not row.is_active:
        log_event(
            logger,
            logging.WARNING,
            "LOGIN_FAILED",
            f"Login failed for {body.email}: reason=\"wrong password\" status=401",
            user_id=str(body.email),
            reason="wrong password",
            status=401,
        )
        raise AppError("LOGIN_FAILED", "Invalid email or password", 401)

    roles = load_user_roles(db, row.id)
    primary_role = roles[0] if roles else "unknown"
    log_event(
        logger,
        logging.INFO,
        "LOGIN_OK",
        f"User {row.email} logged in (roles {', '.join(roles) or 'none'})",
        user_id=row.email,
        role=primary_role,
    )
    access = create_access_token(row.id, row.email, roles)
    refresh = create_refresh_token(row.id, row.email)
    return TokenResponse(access_token=access, refresh_token=refresh)


@router.post("/refresh", response_model=TokenResponse)
def refresh(body: RefreshRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        payload = decode_token(body.refresh_token)
    except Exception as exc:
        email = "unknown"
        log_event(
            logger,
            logging.WARNING,
            "TOKEN_REFRESH_REJECTED",
            f"Refresh token expired for {email}: status=401; user must log in again",
            user_id=email,
            status=401,
        )
        raise AppError("TOKEN_REFRESH_REJECTED", "Refresh token invalid or expired", 401) from exc

    if payload.get("typ") != "refresh":
        raise AppError("TOKEN_REFRESH_REJECTED", "Refresh token invalid or expired", 401)

    user_id = UUID(payload["sub"])
    row = db.execute(
        text("SELECT email, is_active FROM users WHERE id = :id"),
        {"id": user_id},
    ).fetchone()
    if row is None or not row.is_active:
        log_event(
            logger,
            logging.WARNING,
            "TOKEN_REFRESH_REJECTED",
            f"Refresh token expired for {payload.get('email', 'unknown')}: status=401; user must log in again",
            user_id=payload.get("email"),
            status=401,
        )
        raise AppError("TOKEN_REFRESH_REJECTED", "Refresh token invalid or expired", 401)

    roles = load_user_roles(db, user_id)
    log_event(
        logger,
        logging.INFO,
        "TOKEN_REFRESHED",
        f"Access token refreshed for {row.email} (valid {15} min)",
        user_id=row.email,
    )
    access = create_access_token(user_id, row.email, roles)
    new_refresh = create_refresh_token(user_id, row.email)
    return TokenResponse(access_token=access, refresh_token=new_refresh)


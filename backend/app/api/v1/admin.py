from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.logging import log_event
from app.db import get_db
from app.rag.ingest import ingest_corpus
from app.services.webhook_reprocess import reprocess_sync_log
from app.shared.deps import CurrentUser, require_roles
from app.shared.errors import AppError
from app.shared.security import hash_password

router = APIRouter(prefix="/admin", tags=["admin"])
logger = logging.getLogger("medassist")
settings = get_settings()


@router.post("/sync-logs/{sync_log_id}/reprocess")
def reprocess_sync_log_endpoint(
    sync_log_id: int,
    db: Session = Depends(get_db),
    _user=Depends(require_roles("admin")),
):
    try:
        result = reprocess_sync_log(db, sync_log_id)
        log_event(
            logger,
            logging.INFO,
            "WEBHOOK_REPROCESSED",
            f"Admin reprocessed failed webhook event {result['event_id']} successfully",
        )
        return result
    except AppError as exc:
        if exc.code == "ALREADY_PROCESSED":
            raise
        log_event(
            logger,
            logging.ERROR,
            "WEBHOOK_REPROCESS_FAILED",
            f"Admin reprocess failed for sync log {sync_log_id}: {exc.code}",
        )
        raise


@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    _user=Depends(require_roles("admin")),
):
    rows = db.execute(
        text(
            """
            SELECT u.id, u.email, u.full_name, u.phone_e164, u.is_active,
                   COALESCE(array_agg(r.code) FILTER (WHERE r.code IS NOT NULL), '{}') AS roles
            FROM users u
            LEFT JOIN user_roles ur ON ur.user_id = u.id
            LEFT JOIN roles r ON r.id = ur.role_id
            GROUP BY u.id
            ORDER BY u.email
            """
        )
    ).mappings().all()
    return {
        "users": [
            {
                "id": str(r["id"]),
                "email": r["email"],
                "full_name": r["full_name"],
                "phone_e164": r["phone_e164"],
                "is_active": r["is_active"],
                "roles": list(r["roles"]) if r["roles"] else [],
            }
            for r in rows
        ]
    }


class CreateUserBody(BaseModel):
    email: str = Field(min_length=3)
    full_name: str = Field(min_length=1)
    phone_e164: str = Field(min_length=8)
    password: str = Field(min_length=6)
    roles: list[str] = Field(min_length=1)


@router.post("/users")
def create_user(
    body: CreateUserBody,
    db: Session = Depends(get_db),
    _user=Depends(require_roles("admin")),
):
    exists = db.execute(
        text("SELECT 1 FROM users WHERE email = :e"),
        {"e": body.email},
    ).scalar_one_or_none()
    if exists:
        raise AppError("USER_EXISTS", "Email already registered", 409)
    uid = db.execute(
        text(
            """
            INSERT INTO users (full_name, email, phone_e164, password_hash)
            VALUES (:name, :email, :phone, :ph)
            RETURNING id
            """
        ),
        {
            "name": body.full_name,
            "email": body.email,
            "phone": body.phone_e164,
            "ph": hash_password(body.password),
        },
    ).scalar_one()
    for code in body.roles:
        rid = db.execute(text("SELECT id FROM roles WHERE code = :c"), {"c": code}).scalar_one_or_none()
        if rid is None:
            raise AppError("VALIDATION_ERROR", f"Unknown role {code}", 422)
        db.execute(
            text("INSERT INTO user_roles (user_id, role_id) VALUES (:u, :r)"),
            {"u": uid, "r": rid},
        )
    db.commit()
    return {"id": str(uid), "email": body.email}


class PatchUserBody(BaseModel):
    full_name: str | None = None
    phone_e164: str | None = None
    is_active: bool | None = None


@router.patch("/users/{user_id}")
def patch_user(
    user_id: UUID,
    body: PatchUserBody,
    db: Session = Depends(get_db),
    _user=Depends(require_roles("admin")),
):
    fields = []
    params: dict = {"id": user_id}
    if body.full_name is not None:
        fields.append("full_name = :name")
        params["name"] = body.full_name
    if body.phone_e164 is not None:
        fields.append("phone_e164 = :phone")
        params["phone"] = body.phone_e164
    if body.is_active is not None:
        fields.append("is_active = :active")
        params["active"] = body.is_active
    if not fields:
        raise AppError("VALIDATION_ERROR", "No fields to update", 422)
    fields.append("updated_at = now()")
    updated = db.execute(
        text(f"UPDATE users SET {', '.join(fields)} WHERE id = :id RETURNING id"),
        params,
    ).fetchone()
    if updated is None:
        raise AppError("USER_NOT_FOUND", "User not found", 404)
    db.commit()
    return {"id": str(user_id)}


class ReplaceRolesBody(BaseModel):
    roles: list[str]


@router.put("/users/{user_id}/roles")
def replace_user_roles(
    user_id: UUID,
    body: ReplaceRolesBody,
    db: Session = Depends(get_db),
    admin: CurrentUser = Depends(require_roles("admin")),
):
    target = db.execute(
        text("SELECT email FROM users WHERE id = :id"),
        {"id": user_id},
    ).fetchone()
    if target is None:
        raise AppError("USER_NOT_FOUND", "User not found", 404)
    old_roles = db.execute(
        text(
            """
            SELECT r.code FROM user_roles ur
            JOIN roles r ON r.id = ur.role_id
            WHERE ur.user_id = :id
            """
        ),
        {"id": user_id},
    ).scalars().all()
    old_set = set(old_roles)
    new_set = set(body.roles)
    if user_id == admin.id and "admin" in old_set and "admin" not in new_set:
        raise AppError("CANNOT_REMOVE_OWN_ADMIN", "You cannot remove admin from yourself", 409)
    for code in body.roles:
        if db.execute(text("SELECT 1 FROM roles WHERE code = :c"), {"c": code}).scalar_one_or_none() is None:
            raise AppError("VALIDATION_ERROR", f"Unknown role {code}", 422)
    db.execute(text("DELETE FROM user_roles WHERE user_id = :id"), {"id": user_id})
    for code in body.roles:
        rid = db.execute(text("SELECT id FROM roles WHERE code = :c"), {"c": code}).scalar_one()
        db.execute(
            text("INSERT INTO user_roles (user_id, role_id) VALUES (:u, :r)"),
            {"u": user_id, "r": rid},
        )
    db.commit()
    log_event(
        logger,
        logging.INFO,
        "ROLES_UPDATED",
        f"Admin {admin.email} updated roles for {target.email} ({sorted(old_set)} → {sorted(new_set)})",
    )
    return {"id": str(user_id), "roles": body.roles}


@router.get("/medicines")
def admin_list_medicines(
    db: Session = Depends(get_db),
    _user=Depends(require_roles("admin")),
):
    rows = db.execute(
        text(
            """
            SELECT id, sku, name, is_life_saving, price_paise
            FROM medicines ORDER BY sku
            """
        )
    ).mappings().all()
    return {
        "medicines": [
            {
                "id": str(r["id"]),
                "sku": r["sku"],
                "name": r["name"],
                "is_life_saving": r["is_life_saving"],
                "price_paise": int(r["price_paise"]),
            }
            for r in rows
        ]
    }


class CreateMedicineBody(BaseModel):
    sku: str
    name: str
    price_paise: int = Field(ge=0)
    is_life_saving: bool = False


@router.post("/medicines")
def admin_create_medicine(
    body: CreateMedicineBody,
    db: Session = Depends(get_db),
    _user=Depends(require_roles("admin")),
):
    try:
        mid = db.execute(
            text(
                """
                INSERT INTO medicines (sku, name, generic_name, form, strength, price_paise, is_life_saving)
                VALUES (:sku, :name, :name, 'tablet', 'standard', :price, :ls)
                RETURNING id
                """
            ),
            {
                "sku": body.sku,
                "name": body.name,
                "price": body.price_paise,
                "ls": body.is_life_saving,
            },
        ).scalar_one()
    except Exception as exc:
        if "unique" in str(exc).lower():
            raise AppError("MEDICINE_EXISTS", "SKU already exists", 409) from exc
        raise
    db.commit()
    return {"id": str(mid), "sku": body.sku}


class PatchMedicineBody(BaseModel):
    name: str | None = None
    price_paise: int | None = Field(default=None, ge=0)
    is_life_saving: bool | None = None


@router.patch("/medicines/{medicine_id}")
def admin_patch_medicine(
    medicine_id: UUID,
    body: PatchMedicineBody,
    db: Session = Depends(get_db),
    _user=Depends(require_roles("admin")),
):
    fields = []
    params: dict = {"id": medicine_id}
    if body.name is not None:
        fields.append("name = :name")
        params["name"] = body.name
    if body.price_paise is not None:
        fields.append("price_paise = :price")
        params["price"] = body.price_paise
    if body.is_life_saving is not None:
        fields.append("is_life_saving = :ls")
        params["ls"] = body.is_life_saving
    if not fields:
        raise AppError("VALIDATION_ERROR", "No fields to update", 422)
    fields.append("updated_at = now()")
    row = db.execute(
        text(f"UPDATE medicines SET {', '.join(fields)} WHERE id = :id RETURNING sku"),
        params,
    ).fetchone()
    if row is None:
        raise AppError("MEDICINE_NOT_FOUND", "Medicine not found", 404)
    db.commit()
    return {"id": str(medicine_id), "sku": row[0]}


@router.get("/docs")
def admin_list_docs(
    db: Session = Depends(get_db),
    _user=Depends(require_roles("admin")),
):
    rows = db.execute(
        text(
            """
            SELECT id, title, url, licence, medicine_id, ingested_at, content_hash
            FROM doc_sources
            ORDER BY title
            """
        )
    ).mappings().all()
    return {
        "sources": [
            {
                "id": str(r["id"]),
                "title": r["title"],
                "url": r["url"],
                "licence": r["licence"],
                "medicine_id": str(r["medicine_id"]) if r["medicine_id"] else None,
                "ingested_at": r["ingested_at"].isoformat() if r["ingested_at"] else None,
                "content_hash": r["content_hash"],
            }
            for r in rows
        ]
    }


@router.post("/docs")
async def admin_upload_doc(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _user=Depends(require_roles("admin")),
):
    from app.rag.ingest import CORPUS_DIR

    CORPUS_DIR.mkdir(parents=True, exist_ok=True)
    dest = CORPUS_DIR / (file.filename or "upload.md")
    content = await file.read()
    dest.write_bytes(content)
    stats = ingest_corpus(db)
    db.commit()
    return {"saved_as": file.filename, "ingest": stats}


@router.post("/docs/{source_id}/reindex")
def admin_reindex_doc(
    source_id: UUID,
    db: Session = Depends(get_db),
    _user=Depends(require_roles("admin")),
):
    exists = db.execute(
        text("SELECT 1 FROM doc_sources WHERE id = :id"),
        {"id": source_id},
    ).scalar_one_or_none()
    if not exists:
        raise AppError("DOC_NOT_FOUND", "Doc source not found", 404)
    stats = ingest_corpus(db)
    db.commit()
    return {"source_id": str(source_id), "ingest": stats}


@router.get("/sync-logs")
def admin_sync_logs(
    db: Session = Depends(get_db),
    _user=Depends(require_roles("admin")),
):
    rows = db.execute(
        text(
            """
            SELECT id, source, level, workflow, node, message, execution_id, created_at
            FROM sync_logs
            ORDER BY created_at DESC
            LIMIT 100
            """
        )
    ).mappings().all()
    return {
        "logs": [
            {
                "id": r["id"],
                "source": r["source"],
                "level": r["level"],
                "workflow": r["workflow"],
                "node": r["node"],
                "message": r["message"],
                "execution_id": r["execution_id"],
                "created_at": r["created_at"].isoformat(),
            }
            for r in rows
        ]
    }
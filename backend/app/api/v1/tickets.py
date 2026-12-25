from __future__ import annotations

import json
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.logging import log_event
from app.db import get_db
from app.services.ticket_transitions import apply_transition
from app.rag.search import search_docs
from app.services import tickets as ticket_queries
from app.shared.deps import CurrentUser, get_current_user, require_roles
from app.shared.errors import AppError

router = APIRouter(prefix="/tickets", tags=["tickets"])
logger = logging.getLogger("medassist")
settings = get_settings()


@router.get("")
def list_tickets(
    status: str | None = Query(default=None, description="Comma-separated statuses"),
    assigned_to: str | None = Query(default=None),
    date: str | None = Query(default=None, alias="date"),
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("medical_support", "admin")),
):
    statuses = None
    if status:
        statuses = [s.strip().upper() for s in status.split(",") if s.strip()]
    agent_id = None
    if assigned_to == "me":
        agent_id = user.id
    elif assigned_to:
        try:
            agent_id = UUID(assigned_to)
        except ValueError as exc:
            raise AppError("VALIDATION_ERROR", "assigned_to must be me or a UUID", 422) from exc
    items = ticket_queries.list_tickets(
        db,
        statuses=statuses,
        assigned_to=agent_id,
        date_filter=date,
    )
    return {"items": items}


@router.get("/{ticket_id}")
def get_ticket(
    ticket_id: UUID,
    db: Session = Depends(get_db),
    _user: CurrentUser = Depends(require_roles("medical_support", "admin")),
):
    detail = ticket_queries.get_ticket_detail(db, ticket_id)
    if detail is None:
        raise AppError("TICKET_NOT_FOUND", "Ticket not found", 404)
    return detail


@router.post("/{ticket_id}/checkin/resend")
def resend_checkin(
    ticket_id: UUID,
    db: Session = Depends(get_db),
    _user: CurrentUser = Depends(require_roles("medical_support", "admin")),
):
    result = ticket_queries.resend_checkin(db, ticket_id)
    db.commit()
    return result


class SymptomCreate(BaseModel):
    text: str = Field(min_length=1)
    severity: str = Field(pattern="^(mild|moderate|severe)$")


class SymptomStreamRequest(BaseModel):
    text: str = Field(min_length=1)
    severity: str = Field(pattern="^(mild|moderate|severe)$")


@router.post("/{ticket_id}/symptoms")
def log_symptom(
    ticket_id: UUID,
    body: SymptomCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("medical_support")),
):
    _ensure_ticket(db, ticket_id)
    symptom_id = db.execute(
        text(
            """
            INSERT INTO symptom_logs (ticket_id, logged_by, text, severity)
            VALUES (:tid, :uid, :text, :severity)
            RETURNING id
            """
        ),
        {"tid": ticket_id, "uid": user.id, "text": body.text, "severity": body.severity},
    ).scalar_one()
    db.commit()
    log_event(
        logger,
        logging.INFO,
        "SYMPTOM_LOGGED",
        f"Symptom logged on ticket {ticket_id} (severity {body.severity})",
        ticket_id=str(ticket_id),
    )
    return {"symptom_id": str(symptom_id)}


@router.post("/{ticket_id}/symptoms/stream")
def stream_symptom_matches(
    ticket_id: UUID,
    body: SymptomStreamRequest,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("medical_support")),
):
    _ensure_ticket(db, ticket_id)
    symptom_id = db.execute(
        text(
            """
            INSERT INTO symptom_logs (ticket_id, logged_by, text, severity)
            VALUES (:tid, :uid, :text, :severity)
            RETURNING id
            """
        ),
        {"tid": ticket_id, "uid": user.id, "text": body.text, "severity": body.severity},
    ).scalar_one()
    db.commit()
    log_event(
        logger,
        logging.INFO,
        "SYMPTOM_STREAM_STARTED",
        f"Streaming library matches for ticket {ticket_id}",
        ticket_id=str(ticket_id),
    )

    ticket_no = db.execute(
        text("SELECT ticket_no FROM tickets WHERE id = :id"),
        {"id": ticket_id},
    ).scalar_one()
    matches = search_docs(
        db, query=body.text, k=5, ticket_id=ticket_id, ticket_label=ticket_no
    )

    def gen():
        yield f"event: symptom.saved\ndata: {json.dumps({'symptom_id': str(symptom_id)})}\n\n"
        count = 0
        for match in matches:
            count += 1
            payload = {
                "text": match["text"],
                "source_title": match["source_title"],
                "section": match["section"],
                "url": match["url"],
                "score": match["score"],
            }
            yield f"event: match\ndata: {json.dumps(payload)}\n\n"
        suggested = "Consider escalation if symptoms persist"
        if any("warning_sign" in str(m) for m in matches):
            suggested = "Consider escalation if symptoms persist"
        yield f"event: done\ndata: {json.dumps({'count': count, 'suggested_action': suggested})}\n\n"
        log_event(
            logger,
            logging.INFO,
            "SYMPTOM_STREAM_DONE",
            f"Sent {count} matching snippets with citations",
            ticket_id=str(ticket_id),
        )

    return StreamingResponse(gen(), media_type="text/event-stream")


class TicketTransitionBody(BaseModel):
    event: str = Field(min_length=1)
    reason: str | None = None


@router.post("/{ticket_id}/transition")
def ticket_transition(
    ticket_id: UUID,
    body: TicketTransitionBody,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("medical_support", "admin")),
):
    _ensure_ticket(db, ticket_id)
    result = apply_transition(
        db,
        ticket_id,
        body.event,
        actor_type="agent",
        actor_id=user.id,
        reason=body.reason,
    )
    db.commit()
    log_event(
        logger,
        logging.INFO,
        "TICKET_STATUS_CHANGED",
        f"Ticket {ticket_id} moved {result.from_status} → {result.to_status}",
        ticket_id=str(ticket_id),
    )
    return {"status": result.to_status}


@router.post("/{ticket_id}/summary")
def ticket_summary(
    ticket_id: UUID,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(require_roles("medical_support", "admin")),
):
    ticket = db.execute(
        text("SELECT ticket_no FROM tickets WHERE id = :id"),
        {"id": ticket_id},
    ).fetchone()
    if ticket is None:
        raise AppError("TICKET_NOT_FOUND", "Ticket not found", 404)
    ticket_no = ticket.ticket_no
    rows = db.execute(
        text(
            """
            SELECT c.content, s.title, s.url
            FROM symptom_logs sl
            JOIN doc_chunks c ON c.id = ANY(sl.matched_chunk_ids)
            JOIN doc_sources s ON s.id = c.source_id
            WHERE sl.ticket_id = :tid
            LIMIT 3
            """
        ),
        {"tid": ticket_id},
    ).mappings().all()
    if not rows:
        symptoms = db.execute(
            text("SELECT text FROM symptom_logs WHERE ticket_id = :tid ORDER BY created_at ASC LIMIT 1"),
            {"tid": ticket_id},
        ).scalar_one_or_none()
        if not symptoms:
            return {
                "summary": None,
                "message": "No symptoms logged on this ticket yet; add symptoms before requesting a summary",
                "citations": [],
            }
        from app.rag.search import search_docs

        matches = search_docs(db, query=symptoms, ticket_id=ticket_id, ticket_label=ticket_no, k=3)
        if not matches:
            return {
                "summary": None,
                "message": "No matching library snippets found for this ticket (check embedding index / reindex)",
                "citations": [],
            }
        rows = [
            {"content": m["text"], "title": m["source_title"], "url": m["url"]}
            for m in matches
        ]
    citations = [
        {"title": r["title"], "url": r["url"], "excerpt": r["content"][:200]}
        for r in rows
    ]
    context = "\n\n".join(f"- {r['title']}: {r['content'][:400]}" for r in rows)
    from app.services.ai_usage import summarize_with_retry
    from app.shared.ai.base import AIProviderError

    prompt = (
        "Summarise the clinical pointers below for a medical support agent. "
        "Use only the citations provided. Demo only, not medical advice."
    )
    try:
        summary = summarize_with_retry(
            prompt=prompt,
            context=context,
            db=db,
            ticket_id=ticket_id,
            ticket_label=ticket_no,
        )
        db.commit()
    except AIProviderError as exc:
        db.rollback()
        return {
            "summary": None,
            "message": f"Summary unavailable right now ({exc}). Try again later.",
            "citations": citations,
        }
    return {"summary": summary, "message": None, "citations": citations}


def _ensure_ticket(db: Session, ticket_id: UUID) -> None:
    ok = db.execute(text("SELECT 1 FROM tickets WHERE id = :id"), {"id": ticket_id}).scalar_one_or_none()
    if not ok:
        raise AppError("TICKET_NOT_FOUND", "Ticket not found", 404)
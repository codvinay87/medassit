from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.logging import log_event
from app.services.ai_usage import embed_texts_logged
from app.shared.ai.factory import active_embedding_model_label

_settings = get_settings()
logger = logging.getLogger("medassist")


def search_docs(
    db: Session,
    *,
    query: str,
    medicine_id: UUID | None = None,
    k: int = 5,
    min_score: float | None = None,
    ticket_id: UUID | None = None,
    ticket_label: str | None = None,
) -> list[dict[str, Any]]:
    if not query.strip():
        return []
    model = active_embedding_model_label()
    indexed = db.execute(
        text(
            """
            SELECT count(*)::int FROM doc_chunks
            WHERE embedding IS NOT NULL AND embedding_model = :model
            """
        ),
        {"model": model},
    ).scalar_one()
    if indexed == 0:
        log_event(
            logger,
            logging.WARNING,
            "EMBEDDING_MODEL_MISMATCH",
            f"No chunks indexed for {model}; reindex needed — returning no results",
        )
        return []
    if min_score is None:
        ep = _settings.embedding_provider.lower()
        if ep == "fake":
            min_score = 0.0
        elif ep == "ollama":
            min_score = 0.65  # local nomic-embed-text scores below 0.75 on demo symptom phrases
        else:
            min_score = 0.75
    vector = embed_texts_logged(
        db,
        [query],
        ticket_id=ticket_id,
        ticket_label=ticket_label,
        ref_prefix="search",
    )[0]
    vec_literal = "[" + ",".join(f"{v:.8f}" for v in vector) + "]"
    rows = db.execute(
        text(
            """
            SELECT
              c.content,
              c.section,
              s.title AS source_title,
              s.url,
              m.sku,
              1 - (c.embedding <=> CAST(:vec AS vector)) AS score
            FROM doc_chunks c
            JOIN doc_sources s ON s.id = c.source_id
            LEFT JOIN medicines m ON m.id = s.medicine_id
            WHERE c.embedding IS NOT NULL
              AND c.embedding_model = :model
              AND (CAST(:mid AS uuid) IS NULL OR s.medicine_id = CAST(:mid AS uuid))
              AND (1 - (c.embedding <=> CAST(:vec AS vector))) >= :min_score
            ORDER BY c.embedding <=> CAST(:vec AS vector)
            LIMIT :k
            """
        ),
        {
            "vec": vec_literal,
            "mid": str(medicine_id) if medicine_id else None,
            "k": k,
            "min_score": min_score,
            "model": model,
        },
    ).mappings().all()
    return [
        {
            "text": row["content"],
            "source_title": row["source_title"],
            "section": row["section"],
            "url": row["url"],
            "medicine_sku": row["sku"],
            "score": float(row["score"]),
        }
        for row in rows
    ]


def list_medicine_chunks(db: Session, medicine_id: UUID, *, k: int = 3) -> list[dict[str, Any]]:
    rows = db.execute(
        text(
            """
            SELECT
              c.content,
              c.section,
              s.title AS source_title,
              s.url,
              m.sku
            FROM doc_chunks c
            JOIN doc_sources s ON s.id = c.source_id
            LEFT JOIN medicines m ON m.id = s.medicine_id
            WHERE s.medicine_id = :mid
            ORDER BY c.section
            LIMIT :k
            """
        ),
        {"mid": medicine_id, "k": k},
    ).mappings().all()
    return [
        {
            "text": row["content"],
            "source_title": row["source_title"],
            "section": row["section"],
            "url": row["url"],
            "medicine_sku": row["sku"],
            "score": 1.0,
        }
        for row in rows
    ]
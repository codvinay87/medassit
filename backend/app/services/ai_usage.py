from __future__ import annotations

import logging
import time
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.logging import log_event
from app.services.task_costs import record_task_cost
from app.shared.ai.base import AIProviderError, ChatProvider, EmbeddingProvider
from app.shared.ai.factory import get_chat_provider, get_embedding_provider

logger = logging.getLogger("medassist")


def embed_texts_logged(
    db: Session | None,
    texts: list[str],
    *,
    ticket_id: UUID | None = None,
    ticket_label: str | None = None,
    ref_prefix: str = "embed",
) -> list[list[float]]:
    provider = get_embedding_provider()
    start = time.perf_counter()
    try:
        result = provider.embed(texts)
    except AIProviderError as exc:
        log_event(
            logger,
            logging.ERROR,
            "EMBEDDINGS_UNAVAILABLE",
            f"{provider.provider_name}/{provider.model_name} failed: {exc}",
        )
        raise
    ms = int((time.perf_counter() - start) * 1000)
    log_event(
        logger,
        logging.INFO,
        "AI_EMBEDDING_DONE",
        f"{provider.provider_name}/{provider.model_name} embedded {len(texts)} text(s) in {ms} ms",
    )
    if db is not None:
        record_task_cost(
            db,
            ticket_id=ticket_id,
            cost_type=provider.rate_cost_type,
            quantity=result.token_count,
            ref_id=f"{ref_prefix}:{hash(tuple(texts)) & 0xFFFFFFFF:08x}",
            ticket_label=ticket_label,
        )
    return result.vectors


def summarize_with_retry(
    *,
    prompt: str,
    context: str,
    db: Session | None = None,
    ticket_id: UUID | None = None,
    ticket_label: str | None = None,
) -> str:
    provider = get_chat_provider()
    last_err: AIProviderError | None = None
    for attempt in (1, 2):
        try:
            start = time.perf_counter()
            result = provider.summarize(prompt=prompt, context=context)
            ms = int((time.perf_counter() - start) * 1000)
            log_event(
                logger,
                logging.INFO,
                "AI_CHAT_DONE",
                f"{provider.provider_name}/{provider.model_name} summary in {ms} ms (attempt {attempt})",
                ticket_id=str(ticket_id) if ticket_id else None,
            )
            if db is not None:
                record_task_cost(
                    db,
                    ticket_id=ticket_id,
                    cost_type=provider.rate_cost_type,
                    quantity=result.token_count,
                    ref_id=f"summary:{ticket_id}:{attempt}",
                    ticket_label=ticket_label,
                )
            return result.text
        except AIProviderError as exc:
            last_err = exc
            log_event(
                logger,
                logging.WARNING,
                "AI_CHAT_RETRY",
                f"{provider.provider_name}/{provider.model_name} attempt {attempt} failed: {exc}",
            )
    assert last_err is not None
    raise last_err
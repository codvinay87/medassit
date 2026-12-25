from __future__ import annotations

from app.services.ai_usage import embed_texts_logged
from app.shared.ai.base import AIProviderError

EmbeddingsUnavailable = AIProviderError


def embed_texts(texts: list[str], db=None, **kwargs) -> list[list[float]]:
    return embed_texts_logged(db, texts, **kwargs)
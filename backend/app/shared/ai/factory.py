from __future__ import annotations

import os
import sys
from functools import lru_cache

from app.config import Settings, get_settings
from app.shared.ai.base import ChatProvider, EmbeddingProvider
from app.shared.ai.fake import FakeChatProvider, FakeEmbeddingProvider
from app.shared.ai.gemini import GeminiChatProvider, GeminiEmbeddingProvider
from app.shared.ai.ollama import OllamaChatProvider, OllamaEmbeddingProvider


def _running_under_pytest() -> bool:
    return bool(os.environ.get("PYTEST_CURRENT_TEST")) or "pytest" in sys.modules


def _reject_fake_outside_pytest(provider_label: str, value: str) -> None:
    if value == "fake" and not _running_under_pytest():
        raise RuntimeError(
            f"{provider_label} cannot be 'fake' outside pytest. "
            "Use gemini or ollama with the required API keys and URLs configured."
        )


def validate_ai_providers(settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    ep = settings.embedding_provider.lower()
    cp = settings.chat_provider.lower()
    _reject_fake_outside_pytest("EMBEDDING_PROVIDER", ep)
    _reject_fake_outside_pytest("CHAT_PROVIDER", cp)
    if ep == "gemini" and not (settings.gemini_api_key or "").strip():
        raise RuntimeError(
            "EMBEDDING_PROVIDER is gemini but GEMINI_API_KEY is missing. Set the key or choose ollama/fake."
        )
    if ep == "ollama" and not (settings.embeddings_base_url or "").strip():
        raise RuntimeError("EMBEDDING_PROVIDER is ollama but EMBEDDINGS_BASE_URL is missing.")
    if cp == "gemini" and not (settings.gemini_api_key or "").strip():
        raise RuntimeError(
            "CHAT_PROVIDER is gemini but GEMINI_API_KEY is missing. Set the key or choose ollama/fake."
        )
    if cp == "ollama" and not (settings.embeddings_base_url or "").strip():
        raise RuntimeError("CHAT_PROVIDER is ollama but EMBEDDINGS_BASE_URL is missing (Ollama URL).")


@lru_cache
def get_embedding_provider() -> EmbeddingProvider:
    settings = get_settings()
    ep = settings.embedding_provider.lower()
    _reject_fake_outside_pytest("EMBEDDING_PROVIDER", ep)
    if ep == "fake":
        return FakeEmbeddingProvider(dim=settings.embeddings_dim)
    if ep == "ollama":
        return OllamaEmbeddingProvider(
            base_url=settings.embeddings_base_url,
            model=settings.embeddings_model,
            dim=settings.embeddings_dim,
        )
    if ep == "gemini":
        return GeminiEmbeddingProvider(
            api_key=settings.gemini_api_key or "",
            model=settings.gemini_embed_model,
            dim=settings.embeddings_dim,
        )
    raise RuntimeError(f"Unknown EMBEDDING_PROVIDER {ep!r}; use gemini, ollama, or fake.")


@lru_cache
def get_chat_provider() -> ChatProvider:
    settings = get_settings()
    cp = settings.chat_provider.lower()
    _reject_fake_outside_pytest("CHAT_PROVIDER", cp)
    if cp == "fake":
        return FakeChatProvider()
    if cp == "ollama":
        model = settings.summary_model or settings.embeddings_model
        return OllamaChatProvider(base_url=settings.embeddings_base_url, model=model)
    if cp == "gemini":
        return GeminiChatProvider(api_key=settings.gemini_api_key or "", model=settings.gemini_chat_model)
    raise RuntimeError(f"Unknown CHAT_PROVIDER {cp!r}; use gemini, ollama, or fake.")


def active_embedding_model_label() -> str:
    return get_embedding_provider().model_name
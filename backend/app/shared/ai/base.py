from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class EmbedResult:
    vectors: list[list[float]]
    token_count: int
    provider: str
    model: str


@dataclass(frozen=True)
class SummarizeResult:
    text: str
    token_count: int
    provider: str
    model: str


class EmbeddingProvider(Protocol):
    provider_name: str
    model_name: str
    rate_cost_type: str

    def embed(self, texts: list[str]) -> EmbedResult: ...


class ChatProvider(Protocol):
    provider_name: str
    model_name: str
    rate_cost_type: str

    def summarize(self, *, prompt: str, context: str) -> SummarizeResult: ...


class AIProviderError(Exception):
    """Provider call failed after retries; handlers return R-047-style messages."""
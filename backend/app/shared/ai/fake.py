from __future__ import annotations

import hashlib
import math

from app.shared.ai.base import EmbedResult, SummarizeResult


class FakeEmbeddingProvider:
    provider_name = "fake"
    model_name = "fake-embed-768"
    rate_cost_type = "embedding_tokens:fake:fake-embed-768"

    def __init__(self, *, dim: int = 768) -> None:
        self._dim = dim

    def _vec(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode()).digest()
        vals = []
        for i in range(self._dim):
            b = digest[i % len(digest)]
            vals.append((b / 255.0) * 2 - 1)
        norm = math.sqrt(sum(v * v for v in vals)) or 1.0
        return [v / norm for v in vals]

    def embed(self, texts: list[str]) -> EmbedResult:
        token_count = sum(max(1, len(t) // 4) for t in texts)
        return EmbedResult(
            vectors=[self._vec(t) for t in texts],
            token_count=token_count,
            provider=self.provider_name,
            model=self.model_name,
        )


class FakeChatProvider:
    provider_name = "fake"
    model_name = "fake-chat"
    rate_cost_type = "chat_tokens:fake:fake-chat"

    def summarize(self, *, prompt: str, context: str) -> SummarizeResult:
        token_count = max(1, (len(prompt) + len(context)) // 4)
        return SummarizeResult(
            text=f"Fake summary ({len(context)} chars of context).",
            token_count=token_count,
            provider=self.provider_name,
            model=self.model_name,
        )
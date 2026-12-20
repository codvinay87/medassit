from __future__ import annotations

import math

import httpx

from app.shared.ai.base import AIProviderError, EmbedResult, SummarizeResult

_GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"


def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class GeminiEmbeddingProvider:
    def __init__(self, *, api_key: str, model: str, dim: int = 768, timeout: float = 30.0) -> None:
        self.provider_name = "gemini"
        self.model_name = model
        self.rate_cost_type = f"embedding_tokens:gemini:{model}"
        self._api_key = api_key
        self._dim = dim
        self._timeout = timeout

    def embed(self, texts: list[str]) -> EmbedResult:
        vectors: list[list[float]] = []
        token_count = 0
        url = f"{_GEMINI_BASE}/models/{self.model_name}:batchEmbedContents"
        requests = [
            {
                "model": f"models/{self.model_name}",
                "content": {"parts": [{"text": t}]},
                "outputDimensionality": self._dim,
            }
            for t in texts
        ]
        try:
            with httpx.Client(timeout=self._timeout) as client:
                resp = client.post(url, params={"key": self._api_key}, json={"requests": requests})
                resp.raise_for_status()
                data = resp.json()
                for emb in data.get("embeddings", []):
                    raw = emb.get("values") or emb.get("embedding", {}).get("values", [])
                    vectors.append(_normalize(raw))
                token_count = sum(max(1, len(t) // 4) for t in texts)
        except Exception as exc:
            raise AIProviderError(str(exc)) from exc
        if len(vectors) != len(texts):
            raise AIProviderError("Gemini embedding count mismatch")
        return EmbedResult(
            vectors=vectors,
            token_count=token_count,
            provider=self.provider_name,
            model=self.model_name,
        )


class GeminiChatProvider:
    def __init__(self, *, api_key: str, model: str, timeout: float = 45.0) -> None:
        self.provider_name = "gemini"
        self.model_name = model
        self.rate_cost_type = f"chat_tokens:gemini:{model}"
        self._api_key = api_key
        self._timeout = timeout

    def summarize(self, *, prompt: str, context: str) -> SummarizeResult:
        url = f"{_GEMINI_BASE}/models/{self.model_name}:generateContent"
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {"text": context},
                    ]
                }
            ]
        }
        try:
            with httpx.Client(timeout=self._timeout) as client:
                resp = client.post(url, params={"key": self._api_key}, json=payload)
                resp.raise_for_status()
                data = resp.json()
                parts = data["candidates"][0]["content"]["parts"]
                text = parts[0].get("text", "").strip()
        except Exception as exc:
            raise AIProviderError(str(exc)) from exc
        if not text:
            raise AIProviderError("Gemini returned an empty summary")
        token_count = max(1, (len(prompt) + len(context) + len(text)) // 4)
        return SummarizeResult(
            text=text,
            token_count=token_count,
            provider=self.provider_name,
            model=self.model_name,
        )
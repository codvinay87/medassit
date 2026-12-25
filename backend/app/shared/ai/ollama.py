from __future__ import annotations

import httpx

from app.shared.ai.base import AIProviderError, EmbedResult, SummarizeResult


class OllamaEmbeddingProvider:
    def __init__(self, *, base_url: str, model: str, dim: int, timeout: float = 30.0) -> None:
        self.provider_name = "ollama"
        self.model_name = model
        self.rate_cost_type = f"embedding_tokens:ollama:{model}"
        self._base_url = base_url.rstrip("/")
        self._dim = dim
        self._timeout = timeout

    def embed(self, texts: list[str]) -> EmbedResult:
        vectors: list[list[float]] = []
        token_count = 0
        try:
            with httpx.Client(timeout=self._timeout) as client:
                for text in texts:
                    resp = client.post(
                        f"{self._base_url}/api/embeddings",
                        json={"model": self.model_name, "prompt": text},
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    vec = data["embedding"]
                    if len(vec) != self._dim:
                        raise AIProviderError(f"Ollama returned dim {len(vec)}, expected {self._dim}")
                    vectors.append(vec)
                    token_count += max(1, len(text) // 4)
        except Exception as exc:
            raise AIProviderError(str(exc)) from exc
        return EmbedResult(
            vectors=vectors,
            token_count=token_count,
            provider=self.provider_name,
            model=self.model_name,
        )


class OllamaChatProvider:
    def __init__(self, *, base_url: str, model: str, timeout: float = 180.0) -> None:
        self.provider_name = "ollama"
        self.model_name = model
        self.rate_cost_type = f"chat_tokens:ollama:{model}"
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout

    def summarize(self, *, prompt: str, context: str) -> SummarizeResult:
        body = {
            "model": self.model_name,
            "stream": False,
            "prompt": f"{prompt}\n\nContext:\n{context}",
        }
        try:
            with httpx.Client(timeout=self._timeout) as client:
                resp = client.post(f"{self._base_url}/api/generate", json=body)
                resp.raise_for_status()
                text = resp.json().get("response", "").strip()
        except Exception as exc:
            raise AIProviderError(str(exc)) from exc
        if not text:
            raise AIProviderError("Ollama returned an empty summary")
        token_count = max(1, (len(prompt) + len(context) + len(text)) // 4)
        return SummarizeResult(
            text=text,
            token_count=token_count,
            provider=self.provider_name,
            model=self.model_name,
        )
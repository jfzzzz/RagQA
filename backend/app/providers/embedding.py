from __future__ import annotations

import hashlib
import math
from functools import lru_cache

import httpx

from app.core.settings import Settings, get_settings
from app.providers.loader import AIConfigLoader, get_ai_config_loader
from app.providers.models import ResolvedEmbeddingModel


class EmbeddingService:
    def __init__(self, settings: Settings, ai_loader: AIConfigLoader) -> None:
        self.settings = settings
        self.ai_loader = ai_loader

    def embed_texts(
        self,
        texts: list[str],
        *,
        model_key: str | None = None,
    ) -> tuple[ResolvedEmbeddingModel, list[list[float]]]:
        resolved_model = self.ai_loader.resolve_embedding_model(model_key)
        if not texts:
            return resolved_model, []

        if resolved_model.api_key_configured:
            return resolved_model, self._embed_with_remote_provider(texts, resolved_model)

        return resolved_model, self._embed_with_fallback_provider(texts, resolved_model)

    def _embed_with_remote_provider(
        self,
        texts: list[str],
        resolved_model: ResolvedEmbeddingModel,
    ) -> list[list[float]]:
        api_key = self.settings.get_env_value(resolved_model.api_key_env)
        if not api_key:
            return self._embed_with_fallback_provider(texts, resolved_model)

        url = f"{resolved_model.base_url.rstrip('/')}/embeddings"
        headers = {"Authorization": f"Bearer {api_key}"}
        vectors: list[list[float]] = []

        with httpx.Client(timeout=resolved_model.timeout_seconds) as client:
            batch_size = max(1, resolved_model.batch_size)
            for start in range(0, len(texts), batch_size):
                batch = texts[start : start + batch_size]
                payload: dict[str, object] = {
                    "input": batch,
                    "model": resolved_model.model_name,
                    "encoding_format": "float",
                }
                if resolved_model.dimensions is not None:
                    payload["dimensions"] = resolved_model.dimensions

                response = client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                body = response.json()
                data = sorted(body.get("data", []), key=lambda item: item["index"])
                vectors.extend(item["embedding"] for item in data)

        return vectors

    def _embed_with_fallback_provider(
        self,
        texts: list[str],
        resolved_model: ResolvedEmbeddingModel,
    ) -> list[list[float]]:
        dimensions = resolved_model.dimensions or self.settings.embedding_fallback_dimension
        return [self._hash_to_unit_vector(text, dimensions) for text in texts]

    @staticmethod
    def _hash_to_unit_vector(text: str, dimensions: int) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        raw_values = []
        for index in range(dimensions):
            byte_value = digest[index % len(digest)]
            raw_values.append((byte_value / 255.0) * 2 - 1)

        norm = math.sqrt(sum(value * value for value in raw_values)) or 1.0
        return [value / norm for value in raw_values]


@lru_cache(maxsize=1)
def get_embedding_service() -> EmbeddingService:
    return EmbeddingService(get_settings(), get_ai_config_loader())

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.settings import Settings, get_settings
from app.models import Chunk, ChunkEmbedding, Conversation
from app.providers.embedding import EmbeddingService, get_embedding_service


@dataclass(slots=True)
class RetrievedChunk:
    chunk: Chunk
    score: float
    source_id: str | None = None


class DenseRetrievalService:
    def __init__(self, settings: Settings, embedding_service: EmbeddingService) -> None:
        self.settings = settings
        self.embedding_service = embedding_service

    def retrieve(
        self,
        session: Session,
        *,
        conversation_id: UUID,
        query_text: str,
        query_embedding: list[float] | None = None,
        top_k: int | None = None,
    ) -> list[RetrievedChunk]:
        conversation = session.scalar(
            select(Conversation)
            .options(selectinload(Conversation.scopes))
            .where(Conversation.id == conversation_id)
        )
        if conversation is None:
            raise LookupError("Conversation not found.")

        scope = conversation.active_scope
        if scope is None:
            raise LookupError("Conversation scope missing.")

        return self._retrieve_by_kb(
            session,
            knowledge_base_id=scope.knowledge_base_id,
            query_text=query_text,
            query_embedding=query_embedding,
            top_k=top_k,
        )

    def debug_retrieve(
        self,
        session: Session,
        *,
        knowledge_base_id: UUID,
        query_text: str,
        top_k: int | None = None,
        include_embeddings: bool = False,
    ) -> tuple[str, str, list[RetrievedChunk], list[float] | None]:
        """检索调试，可选返回 query embedding 向量。"""
        selected_model_key = self._select_embedding_model_key_from_kb(session, knowledge_base_id)

        query_embedding: list[float] | None = None
        if include_embeddings:
            _, embeddings = self.embedding_service.embed_texts([query_text], model_key=selected_model_key)
            query_embedding = embeddings[0]

        results = self._retrieve_by_kb(
            session,
            knowledge_base_id=knowledge_base_id,
            query_text=query_text,
            query_embedding=query_embedding,
            top_k=top_k,
        )

        model_info = self.embedding_service.resolve_model(selected_model_key)
        model_name = model_info.model_name if model_info else (selected_model_key or "unknown")

        return selected_model_key or "unknown", model_name, results, query_embedding

    def _retrieve_by_kb(
        self,
        session: Session,
        *,
        knowledge_base_id: UUID,
        query_text: str,
        query_embedding: list[float] | None = None,
        top_k: int | None = None,
    ) -> list[RetrievedChunk]:
        stmt = (
            select(ChunkEmbedding, Chunk)
            .join(Chunk, ChunkEmbedding.chunk_id == Chunk.id)
            .options(selectinload(Chunk.document))
            .where(
                ChunkEmbedding.knowledge_base_id == knowledge_base_id,
                ChunkEmbedding.is_active.is_(True),
            )
        )
        rows = session.execute(stmt).all()
        if not rows:
            return []

        selected_model_key = self._select_embedding_model_key(rows)
        if selected_model_key is not None:
            rows = [
                (embedding, chunk)
                for embedding, chunk in rows
                if embedding.model_key == selected_model_key
            ]

        if query_embedding is None:
            _, embeddings = self.embedding_service.embed_texts([query_text], model_key=selected_model_key)
            query_embedding = embeddings[0]

        ranked = [
            RetrievedChunk(
                chunk=chunk,
                score=self._cosine_similarity(query_embedding, embedding.embedding),
            )
            for embedding, chunk in rows
        ]
        ranked.sort(key=lambda item: item.score, reverse=True)

        limit = top_k or self.settings.retrieval_top_k
        return ranked[:limit]

    @staticmethod
    def _select_embedding_model_key(rows: list[tuple[ChunkEmbedding, Chunk]]) -> str | None:
        if not rows:
            return None

        counts = Counter(embedding.model_key for embedding, _ in rows)
        return max(
            counts.items(),
            key=lambda item: (item[1], item[0]),
        )[0]

    def _select_embedding_model_key_from_kb(self, session: Session, knowledge_base_id: UUID) -> str | None:
        stmt = (
            select(ChunkEmbedding.model_key)
            .where(
                ChunkEmbedding.knowledge_base_id == knowledge_base_id,
                ChunkEmbedding.is_active.is_(True),
            )
            .distinct()
        )
        model_keys = list(session.scalars(stmt))
        if not model_keys:
            return None

        from collections import Counter
        counts = Counter(model_keys)
        return max(counts.items(), key=lambda item: (item[1], item[0]))[0]

    @staticmethod
    def _cosine_similarity(left: list[float], right: list[float]) -> float:
        if not left or not right or len(left) != len(right):
            return -1.0

        dot = sum(a * b for a, b in zip(left, right, strict=False))
        left_norm = math.sqrt(sum(value * value for value in left))
        right_norm = math.sqrt(sum(value * value for value in right))
        if left_norm == 0 or right_norm == 0:
            return -1.0
        return dot / (left_norm * right_norm)


@lru_cache(maxsize=1)
def get_dense_retrieval_service() -> DenseRetrievalService:
    return DenseRetrievalService(get_settings(), get_embedding_service())

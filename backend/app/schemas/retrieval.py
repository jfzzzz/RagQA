from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ChunkDebugInfo(BaseModel):
    chunk_id: UUID
    source_label: str
    content_preview: str
    score: float
    token_count: int
    embedding: list[float] | None = None


class RetrievalDebugRequest(BaseModel):
    knowledge_base_id: UUID
    query: str
    top_k: int = 6
    include_embeddings: bool = False


class RetrievalDebugResponse(BaseModel):
    query: str
    embedding_model: str
    query_embedding_model_key: str
    query_embedding: list[float] | None = None
    chunks: list[ChunkDebugInfo]
    context_text: str


class RetrievalLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    user_message_id: UUID
    query_text: str
    results: list[dict]
    context_snapshot: list[dict]
    created_at: datetime

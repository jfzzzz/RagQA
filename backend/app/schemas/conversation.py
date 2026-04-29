from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ConversationCreate(BaseModel):
    knowledge_base_id: UUID


class ConversationUpdate(BaseModel):
    title: str


class ConversationScopeRead(BaseModel):
    id: UUID
    knowledge_base_id: UUID
    is_active: bool
    created_at: datetime


class ConversationRead(BaseModel):
    id: UUID
    title: str | None
    created_at: datetime
    updated_at: datetime
    scope: ConversationScopeRead


class CitationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_id: str
    source_label: str
    snippet: str
    chunk_id: UUID
    created_at: datetime


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    conversation_id: UUID
    role: str
    status: str
    content: str
    created_at: datetime
    updated_at: datetime
    citations: list[CitationRead] = []

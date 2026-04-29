from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel


class ChatStreamRequest(BaseModel):
    conversation_id: UUID
    content: str
    model_key: str | None = None

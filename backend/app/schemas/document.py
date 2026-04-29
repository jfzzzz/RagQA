from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class DocumentUploadResponse(BaseModel):
    document_id: UUID
    job_id: UUID
    status: str


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    knowledge_base_id: UUID
    filename: str
    file_ext: str
    mime_type: str | None
    file_size: int
    file_hash: str
    storage_path: str
    parse_status: str
    index_status: str
    error_message: str | None
    created_at: datetime
    updated_at: datetime

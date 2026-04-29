from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from uuid import UUID

from app.core.settings import Settings, get_settings


class LocalStorageService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def write_document(self, knowledge_base_id: UUID, document_id: UUID, file_ext: str, content: bytes) -> Path:
        target_dir = self.settings.storage_local_path / str(knowledge_base_id)
        target_dir.mkdir(parents=True, exist_ok=True)

        target_path = target_dir / f"{document_id}.{file_ext}"
        target_path.write_bytes(content)
        return target_path


@lru_cache(maxsize=1)
def get_storage_service() -> LocalStorageService:
    return LocalStorageService(get_settings())

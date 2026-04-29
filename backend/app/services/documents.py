from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path
from uuid import UUID

from fastapi import BackgroundTasks, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.settings import Settings, get_settings
from app.models import (
    Document,
    IndexStatus,
    Job,
    JobStatus,
    JobTargetType,
    JobType,
    KnowledgeBaseStatus,
    ParseStatus,
)
from app.schemas.document import DocumentUploadResponse
from app.services.indexing import IndexingService, get_indexing_service
from app.services.knowledge_bases import KnowledgeBaseService, get_knowledge_base_service
from app.services.storage import LocalStorageService, get_storage_service

import logging

logger = logging.getLogger(__name__)


class DocumentValidationError(ValueError):
    pass


class DocumentIngestionService:
    def __init__(
        self,
        settings: Settings,
        storage_service: LocalStorageService,
        knowledge_base_service: KnowledgeBaseService,
        indexing_service: IndexingService,
    ) -> None:
        self.settings = settings
        self.storage_service = storage_service
        self.knowledge_base_service = knowledge_base_service
        self.indexing_service = indexing_service

    def list_documents(self, session: Session, knowledge_base_id: UUID | None = None) -> list[Document]:
        query = select(Document).order_by(Document.created_at.desc())
        if knowledge_base_id is not None:
            query = query.where(Document.knowledge_base_id == knowledge_base_id)
        return list(session.scalars(query))

    def get_document(self, session: Session, document_id: UUID) -> Document | None:
        return session.get(Document, document_id)

    def create_upload(
        self,
        session: Session,
        *,
        knowledge_base_id: UUID,
        upload_file: UploadFile,
        background_tasks: BackgroundTasks,
    ) -> DocumentUploadResponse:
        knowledge_base = self.knowledge_base_service.get_knowledge_base(session, knowledge_base_id)
        if knowledge_base is None:
            raise DocumentValidationError("Knowledge base does not exist.")
        if knowledge_base.status != KnowledgeBaseStatus.ACTIVE.value:
            raise DocumentValidationError("Knowledge base is not active.")

        filename = Path((upload_file.filename or "").strip()).name
        if not filename:
            raise DocumentValidationError("Uploaded file must have a valid filename.")

        file_ext = Path(filename).suffix.lower().lstrip(".")
        if not file_ext:
            raise DocumentValidationError("Uploaded file must include an extension.")

        allowed_extensions = {
            item.strip().lower()
            for item in self.settings.allowed_file_extensions.split(",")
            if item.strip()
        }
        if file_ext not in allowed_extensions:
            raise DocumentValidationError(f"Unsupported file extension: {file_ext}")

        content = upload_file.file.read()
        if not content:
            raise DocumentValidationError("Uploaded file is empty.")

        max_bytes = self.settings.max_file_size_mb * 1024 * 1024
        if len(content) > max_bytes:
            raise DocumentValidationError("Uploaded file exceeds the configured size limit.")

        file_hash = hashlib.sha256(content).hexdigest()
        existing_document = session.scalar(
            select(Document).where(
                Document.knowledge_base_id == knowledge_base.id,
                Document.file_hash == file_hash,
            )
        )
        if existing_document is not None:
            raise DocumentValidationError("An identical document already exists in this knowledge base.")

        document = Document(
            knowledge_base_id=knowledge_base.id,
            filename=filename,
            file_ext=file_ext,
            mime_type=upload_file.content_type,
            file_size=len(content),
            file_hash=file_hash,
            storage_path="",
            parse_status=ParseStatus.PENDING.value,
            index_status=IndexStatus.PENDING.value,
        )
        session.add(document)
        session.flush()

        storage_path = self.storage_service.write_document(knowledge_base.id, document.id, file_ext, content)
        document.storage_path = str(storage_path)

        job = Job(
            job_type=JobType.INDEX.value,
            target_type=JobTargetType.DOCUMENT.value,
            target_id=document.id,
            status=JobStatus.PENDING.value,
            progress=0,
            attempts=0,
        )
        session.add(job)
        self.knowledge_base_service.ensure_default_retrieval_profile(session)
        session.commit()
        session.refresh(job)

        background_tasks.add_task(self.indexing_service.process_job, job.id)

        return DocumentUploadResponse(
            document_id=document.id,
            job_id=job.id,
            status=job.status,
        )

    def delete_document(self, session: Session, document_id: UUID) -> None:
        document = self.get_document(session, document_id)
        if document is None:
            raise DocumentValidationError("Document not found.")

        path = Path(document.storage_path)
        if path.exists():
            path.unlink(missing_ok=True)
            logger.info("Deleted document file: %s", path)

        session.delete(document)
        session.commit()
        logger.info("Deleted document record: %s", document_id)

    def reindex_document(
        self,
        session: Session,
        document_id: UUID,
        background_tasks: BackgroundTasks,
    ) -> DocumentUploadResponse:
        document = self.get_document(session, document_id)
        if document is None:
            raise DocumentValidationError("Document not found.")

        if not Path(document.storage_path).exists():
            raise DocumentValidationError("Document file is missing, cannot reindex.")

        document.parse_status = ParseStatus.PENDING.value
        document.index_status = IndexStatus.PENDING.value
        document.error_message = None

        job = Job(
            job_type=JobType.REINDEX.value,
            target_type=JobTargetType.DOCUMENT.value,
            target_id=document.id,
            status=JobStatus.PENDING.value,
            progress=0,
            attempts=0,
        )
        session.add(job)
        session.commit()
        session.refresh(job)

        background_tasks.add_task(self.indexing_service.process_job, job.id)

        return DocumentUploadResponse(
            document_id=document.id,
            job_id=job.id,
            status=job.status,
        )


@lru_cache(maxsize=1)
def get_document_ingestion_service() -> DocumentIngestionService:
    return DocumentIngestionService(
        get_settings(),
        get_storage_service(),
        get_knowledge_base_service(),
        get_indexing_service(),
    )

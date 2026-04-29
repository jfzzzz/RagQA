from __future__ import annotations

import io

import pytest
from fastapi import BackgroundTasks, UploadFile

from app.db.session import get_session_factory
from app.models import KnowledgeBase, KnowledgeBaseStatus
from app.services.documents import DocumentValidationError, get_document_ingestion_service


def test_document_upload_rejects_unsupported_extension(stage1_test_env) -> None:
    session = get_session_factory()()
    try:
        kb = KnowledgeBase(name="kb_ext", status=KnowledgeBaseStatus.ACTIVE.value)
        session.add(kb)
        session.commit()
        session.refresh(kb)

        service = get_document_ingestion_service()
        upload_file = UploadFile(
            filename="evil.exe",
            file=io.BytesIO(b"data"),
        )

        with pytest.raises(DocumentValidationError):
            service.create_upload(
                session,
                knowledge_base_id=kb.id,
                upload_file=upload_file,
                background_tasks=BackgroundTasks(),
            )
    finally:
        session.close()


def test_document_upload_rejects_empty_file(stage1_test_env) -> None:
    session = get_session_factory()()
    try:
        kb = KnowledgeBase(name="kb_empty", status=KnowledgeBaseStatus.ACTIVE.value)
        session.add(kb)
        session.commit()
        session.refresh(kb)

        service = get_document_ingestion_service()
        upload_file = UploadFile(
            filename="note.txt",
            file=io.BytesIO(b""),
        )

        with pytest.raises(DocumentValidationError):
            service.create_upload(
                session,
                knowledge_base_id=kb.id,
                upload_file=upload_file,
                background_tasks=BackgroundTasks(),
            )
    finally:
        session.close()

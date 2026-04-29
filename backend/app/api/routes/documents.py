from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.db.session import get_db_session
from app.schemas.document import DocumentRead, DocumentUploadResponse
from app.services.documents import DocumentIngestionService, DocumentValidationError, get_document_ingestion_service

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.post("", response_model=DocumentUploadResponse, status_code=status.HTTP_202_ACCEPTED)
def upload_document(
    background_tasks: BackgroundTasks,
    knowledge_base_id: UUID = Form(...),
    file: UploadFile = File(...),
    session: Session = Depends(get_db_session),
    service: DocumentIngestionService = Depends(get_document_ingestion_service),
) -> DocumentUploadResponse:
    try:
        return service.create_upload(
            session,
            knowledge_base_id=knowledge_base_id,
            upload_file=file,
            background_tasks=background_tasks,
        )
    except DocumentValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("", response_model=list[DocumentRead])
def list_documents(
    knowledge_base_id: UUID | None = Query(default=None),
    session: Session = Depends(get_db_session),
    service: DocumentIngestionService = Depends(get_document_ingestion_service),
) -> list[DocumentRead]:
    return [
        DocumentRead.model_validate(item)
        for item in service.list_documents(session, knowledge_base_id=knowledge_base_id)
    ]


@router.get("/{document_id}", response_model=DocumentRead)
def get_document(
    document_id: UUID,
    session: Session = Depends(get_db_session),
    service: DocumentIngestionService = Depends(get_document_ingestion_service),
) -> DocumentRead:
    document = service.get_document(session, document_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    return DocumentRead.model_validate(document)


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: UUID,
    session: Session = Depends(get_db_session),
    service: DocumentIngestionService = Depends(get_document_ingestion_service),
) -> None:
    try:
        service.delete_document(session, document_id)
    except DocumentValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/{document_id}/reindex", response_model=DocumentUploadResponse, status_code=status.HTTP_202_ACCEPTED)
def reindex_document(
    document_id: UUID,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_db_session),
    service: DocumentIngestionService = Depends(get_document_ingestion_service),
) -> DocumentUploadResponse:
    try:
        return service.reindex_document(session, document_id, background_tasks)
    except DocumentValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

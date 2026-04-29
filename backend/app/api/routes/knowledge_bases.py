from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db_session
from app.schemas.knowledge_base import KnowledgeBaseCreate, KnowledgeBaseRead
from app.services.knowledge_bases import KnowledgeBaseService, get_knowledge_base_service

router = APIRouter(prefix="/api/knowledge-bases", tags=["knowledge-bases"])


@router.post("", response_model=KnowledgeBaseRead, status_code=status.HTTP_201_CREATED)
def create_knowledge_base(
    payload: KnowledgeBaseCreate,
    session: Session = Depends(get_db_session),
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> KnowledgeBaseRead:
    try:
        knowledge_base = service.create_knowledge_base(session, payload)
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Knowledge base name already exists.",
        ) from exc

    return KnowledgeBaseRead.model_validate(knowledge_base)


@router.get("", response_model=list[KnowledgeBaseRead])
def list_knowledge_bases(
    session: Session = Depends(get_db_session),
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> list[KnowledgeBaseRead]:
    return [KnowledgeBaseRead.model_validate(item) for item in service.list_knowledge_bases(session)]


@router.get("/{knowledge_base_id}", response_model=KnowledgeBaseRead)
def get_knowledge_base(
    knowledge_base_id: UUID,
    session: Session = Depends(get_db_session),
    service: KnowledgeBaseService = Depends(get_knowledge_base_service),
) -> KnowledgeBaseRead:
    knowledge_base = service.get_knowledge_base(session, knowledge_base_id)
    if knowledge_base is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Knowledge base not found.")

    return KnowledgeBaseRead.model_validate(knowledge_base)

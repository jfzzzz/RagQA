from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db_session
from app.models import Conversation
from app.schemas.conversation import (
    ConversationCreate,
    ConversationRead,
    ConversationScopeRead,
    ConversationUpdate,
    MessageRead,
)
from app.schemas.retrieval import RetrievalLogRead
from app.services.conversations import ConversationService, get_conversation_service

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


def _to_read_model(conversation: Conversation) -> ConversationRead:
    scope = conversation.active_scope
    if scope is None:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Conversation scope missing.")

    return ConversationRead(
        id=conversation.id,
        title=conversation.title,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        scope=ConversationScopeRead(
            id=scope.id,
            knowledge_base_id=scope.knowledge_base_id,
            is_active=scope.is_active,
            created_at=scope.created_at,
        ),
    )


@router.post("", response_model=ConversationRead, status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreate,
    session: Session = Depends(get_db_session),
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationRead:
    try:
        conversation = service.create_conversation(session, payload)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return _to_read_model(conversation)


@router.get("", response_model=list[ConversationRead])
def list_conversations(
    session: Session = Depends(get_db_session),
    service: ConversationService = Depends(get_conversation_service),
) -> list[ConversationRead]:
    return [_to_read_model(item) for item in service.list_conversations(session)]


@router.get("/{conversation_id}/messages", response_model=list[MessageRead])
def get_conversation_messages(
    conversation_id: UUID,
    session: Session = Depends(get_db_session),
    service: ConversationService = Depends(get_conversation_service),
) -> list[MessageRead]:
    conversation = service.get_conversation(session, conversation_id)
    if conversation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    messages = service.get_conversation_messages(session, conversation_id)
    return [MessageRead.model_validate(msg) for msg in messages]


@router.patch("/{conversation_id}", response_model=ConversationRead)
def update_conversation(
    conversation_id: UUID,
    payload: ConversationUpdate,
    session: Session = Depends(get_db_session),
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationRead:
    try:
        conversation = service.update_conversation(session, conversation_id, payload.title)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return _to_read_model(conversation)


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: UUID,
    session: Session = Depends(get_db_session),
    service: ConversationService = Depends(get_conversation_service),
) -> None:
    try:
        service.delete_conversation(session, conversation_id)
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/{conversation_id}/retrieval-logs", response_model=list[RetrievalLogRead])
def get_conversation_retrieval_logs(
    conversation_id: UUID,
    session: Session = Depends(get_db_session),
    service: ConversationService = Depends(get_conversation_service),
) -> list[RetrievalLogRead]:
    conversation = service.get_conversation(session, conversation_id)
    if conversation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )

    logs = service.get_retrieval_logs(session, conversation_id)
    return [RetrievalLogRead.model_validate(log) for log in logs]

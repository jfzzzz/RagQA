from __future__ import annotations

import uuid
from functools import lru_cache

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.settings import Settings, get_settings
from app.models import Conversation, ConversationScope, KnowledgeBase, Message, RetrievalLog
from app.schemas.conversation import ConversationCreate


class ConversationService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def auto_title(self, session: Session, conversation_id: uuid.UUID, user_msg: str, assistant_msg: str) -> str | None:
        """根据首次对话内容生成会话标题，LLM 不可用时 fallback。"""
        conversation = session.get(Conversation, conversation_id)
        if conversation is None or conversation.title is not None:
            return conversation.title if conversation else None

        title = self._generate_title_with_llm(user_msg, assistant_msg)
        if title is None:
            title = f"{user_msg[:20]}..." if len(user_msg) > 20 else user_msg

        conversation.title = title
        session.commit()
        session.refresh(conversation)
        return title

    def _generate_title_with_llm(self, user_msg: str, assistant_msg: str) -> str | None:
        prompt = (
            "请为以下对话生成一个简短标题（不超过15字，不要加引号）：\n"
            f"用户：{user_msg[:50]}\n"
            f"助手：{assistant_msg[:100]}"
        )
        try:
            from app.services.llm import get_llm_service
            llm = get_llm_service()
            tokens = list(llm.stream_answer(prompt=prompt))
            title = "".join(tokens).strip().strip('"').strip("'")
            return title[:50] if title else None
        except Exception:
            return None

    def create_conversation(self, session: Session, payload: ConversationCreate) -> Conversation:
        knowledge_base = session.get(KnowledgeBase, payload.knowledge_base_id)
        if knowledge_base is None:
            raise LookupError("Knowledge base not found.")

        conversation = Conversation()
        conversation.scopes.append(
            ConversationScope(
                knowledge_base_id=payload.knowledge_base_id,
                is_active=True,
            )
        )
        session.add(conversation)
        session.commit()
        session.refresh(conversation)
        return conversation

    def get_conversation(self, session: Session, conversation_id: uuid.UUID) -> Conversation | None:
        return session.scalar(
            select(Conversation)
            .options(selectinload(Conversation.scopes))
            .where(Conversation.id == conversation_id)
        )

    def list_conversations(self, session: Session) -> list[Conversation]:
        stmt = (
            select(Conversation)
            .options(selectinload(Conversation.scopes))
            .order_by(Conversation.updated_at.desc())
        )
        return list(session.scalars(stmt))

    def get_conversation_messages(self, session: Session, conversation_id: uuid.UUID) -> list[Message]:
        stmt = (
            select(Message)
            .options(selectinload(Message.citations))
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc())
        )
        return list(session.scalars(stmt))

    def get_retrieval_logs(self, session: Session, conversation_id: uuid.UUID) -> list[RetrievalLog]:
        stmt = (
            select(RetrievalLog)
            .where(RetrievalLog.conversation_id == conversation_id)
            .order_by(RetrievalLog.created_at.desc())
        )
        return list(session.scalars(stmt))

    def update_conversation(self, session: Session, conversation_id: uuid.UUID, title: str) -> Conversation:
        conversation = session.get(Conversation, conversation_id)
        if conversation is None:
            raise LookupError("Conversation not found.")
        conversation.title = title
        session.commit()
        session.refresh(conversation)
        return conversation

    def delete_conversation(self, session: Session, conversation_id: uuid.UUID) -> None:
        conversation = session.get(Conversation, conversation_id)
        if conversation is None:
            raise LookupError("Conversation not found.")
        session.delete(conversation)
        session.commit()


@lru_cache(maxsize=1)
def get_conversation_service() -> ConversationService:
    return ConversationService(get_settings())

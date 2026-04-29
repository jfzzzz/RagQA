from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from functools import lru_cache
from typing import Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.settings import Settings, get_settings
from app.models import Citation, Conversation, Message, RetrievalLog
from app.schemas.chat import ChatStreamRequest
from app.services.conversations import get_conversation_service
from app.services.llm import LLMService, get_llm_service
from app.services.retrieval import DenseRetrievalService, RetrievedChunk, get_dense_retrieval_service


class ChatService:
    def __init__(
        self,
        settings: Settings,
        retrieval_service: DenseRetrievalService,
        llm_service: LLMService,
    ) -> None:
        self.settings = settings
        self.retrieval_service = retrieval_service
        self.llm_service = llm_service

    def stream_chat(self, session: Session, payload: ChatStreamRequest) -> Iterator[bytes]:
        conversation = session.scalar(
            select(Conversation)
            .options(selectinload(Conversation.scopes))
            .where(Conversation.id == payload.conversation_id),
        )
        if conversation is None:
            raise LookupError("Conversation not found.")

        # 首次对话标记（无标题 = 新会话）
        needs_auto_title = conversation.title is None

        user_message = Message(
            conversation_id=conversation.id,
            role="user",
            status="completed",
            content=payload.content.strip(),
        )
        session.add(user_message)
        session.commit()
        session.refresh(user_message)

        yield self._event(
            "message_start",
            {
                "conversation_id": str(conversation.id),
                "user_message_id": str(user_message.id),
            },
        )

        try:
            retrieved = self.retrieval_service.retrieve(
                session,
                conversation_id=conversation.id,
                query_text=user_message.content,
            )
            for index, item in enumerate(retrieved, start=1):
                item.source_id = f"S{index}"

            prompt = self._build_prompt(user_message.content, retrieved)
            chunks: list[str] = []
            for token in self.llm_service.stream_answer(prompt=prompt, model_key=payload.model_key):
                chunks.append(token)
                yield self._event("token", {"text": token})

            assistant_content = "".join(chunks).strip()
            assistant_message = Message(
                conversation_id=conversation.id,
                role="assistant",
                status="completed",
                content=assistant_content,
            )
            session.add(assistant_message)
            conversation.updated_at = datetime.now(timezone.utc)
            session.flush()

            citations = self._create_citations(session, assistant_message, retrieved)
            retrieval_log = RetrievalLog(
                conversation_id=conversation.id,
                user_message_id=user_message.id,
                query_text=user_message.content,
                results=[
                    {
                        "source_id": item.source_id,
                        "chunk_id": str(item.chunk.id),
                        "score": item.score,
                        "source_label": item.chunk.source_label,
                    }
                    for item in retrieved
                ],
                context_snapshot=[
                    {
                        "source_id": item.source_id,
                        "content": item.chunk.content,
                        "source_label": item.chunk.source_label,
                    }
                    for item in retrieved
                ],
            )
            session.add(retrieval_log)
            session.commit()
            session.refresh(assistant_message)

            for citation in citations:
                yield self._event(
                    "citation",
                    {
                        "source_id": citation.source_id,
                        "document_title": self._document_title_for_citation(citation, retrieved),
                        "source_label": citation.source_label,
                        "snippet": citation.snippet,
                        "chunk_id": str(citation.chunk_id),
                    },
                )

            # 首次对话后自动生成标题
            conversation_title: str | None = None
            if needs_auto_title:
                conversation_title = get_conversation_service().auto_title(
                    session,
                    conversation_id=conversation.id,
                    user_msg=user_message.content,
                    assistant_msg=assistant_content,
                )

            message_end_payload: dict = {"message_id": str(assistant_message.id)}
            if conversation_title is not None:
                message_end_payload["conversation_title"] = conversation_title
            yield self._event("message_end", message_end_payload)
        except Exception as exc:
            session.rollback()
            yield self._event("error", {"message": str(exc)})

    def _create_citations(
        self,
        session: Session,
        assistant_message: Message,
        retrieved: list[RetrievedChunk],
    ) -> list[Citation]:
        source_map = {
            item.source_id: item
            for item in retrieved
            if item.source_id is not None
        }
        citation_ids = []
        for source_id in re.findall(r"\[(S\d+)\]", assistant_message.content):
            if source_id in source_map and source_id not in citation_ids:
                citation_ids.append(source_id)

        citations: list[Citation] = []
        for source_id in citation_ids:
            item = source_map[source_id]
            citation = Citation(
                message_id=assistant_message.id,
                chunk_id=item.chunk.id,
                source_id=source_id,
                source_label=item.chunk.source_label,
                snippet=item.chunk.content_preview,
            )
            session.add(citation)
            citations.append(citation)
        return citations

    @staticmethod
    def _build_prompt(question: str, retrieved: list[RetrievedChunk]) -> str:
        source_blocks = []
        for item in retrieved:
            source_id = item.source_id or "S?"
            source_blocks.append(
                f"[{source_id}]\n"
                f"来源：{item.chunk.source_label}\n"
                f"内容：{item.chunk.content}"
            )
        joined_sources = "\n\n".join(source_blocks) if source_blocks else "无可用来源。"
        return (
            "你是知识库问答助手。只能依据给定来源回答，并在结论后使用 [S1] 这类编号引用。"
            "如果来源不足，请明确说明资料不足。\n\n"
            f"问题：{question}\n\n"
            f"来源：\n{joined_sources}"
        )

    @staticmethod
    def _document_title_for_citation(citation: Citation, retrieved: list[RetrievedChunk]) -> str:
        for item in retrieved:
            if item.chunk.id == citation.chunk_id:
                document = item.chunk.document
                if document is not None:
                    return document.filename
                break
        return citation.source_label

    @staticmethod
    def _event(event: str, payload: dict) -> bytes:
        return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n".encode("utf-8")


@lru_cache(maxsize=1)
def get_chat_service() -> ChatService:
    return ChatService(get_settings(), get_dense_retrieval_service(), get_llm_service())

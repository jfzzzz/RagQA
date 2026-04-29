from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from app.db.session import get_session_factory
from app.main import create_app
from app.models import Chunk, ChunkEmbedding, Citation, Document, Message, RetrievalLog
from app.core.settings import get_settings
from app.services.chat import ChatService, get_chat_service
from app.services.retrieval import get_dense_retrieval_service
from app.services.llm import LLMService, get_llm_service


class FakeLLMService(LLMService):
    def __init__(self) -> None:
        pass

    def stream_answer(self, *, prompt: str, model_key: str | None = None):
        yield "根据制度，差旅审批需要部门负责人确认"
        yield " [S1]"


def test_chat_stream_emits_events_and_persists_records(stage1_test_env) -> None:
    client = TestClient(create_app())
    client.app.dependency_overrides[get_chat_service] = lambda: ChatService(
        get_settings(),
        get_dense_retrieval_service(),
        FakeLLMService(),
    )

    kb_response = client.post(
        "/api/knowledge-bases",
        json={"name": "kb_chat", "description": "chat integration"},
    )
    assert kb_response.status_code == 201
    kb_id = kb_response.json()["data"]["id"]

    conversation_response = client.post(
        "/api/conversations",
        json={"knowledge_base_id": kb_id},
    )
    assert conversation_response.status_code == 201
    conversation_id = conversation_response.json()["data"]["id"]

    session = get_session_factory()()
    try:
        document_id = uuid.uuid4()
        document = Document(
            id=document_id,
            knowledge_base_id=uuid.UUID(kb_id),
            filename="travel-policy.pdf",
            file_ext=".pdf",
            mime_type="application/pdf",
            file_size=1024,
            file_hash="doc-hash",
            storage_path="/tmp/travel-policy.pdf",
            parse_status="completed",
            index_status="completed",
        )
        session.add(document)
        chunk = Chunk(
            knowledge_base_id=uuid.UUID(kb_id),
            document_id=document_id,
            chunk_index=0,
            page_no=2,
            section_path=["差旅制度"],
            char_start=0,
            char_end=20,
            token_count=6,
            content="差旅审批需要部门负责人确认。",
            content_preview="差旅审批需要部门负责人确认。",
            source_label="差旅制度-P2",
            content_hash="chat-hash",
            block_type="paragraph",
        )
        session.add(chunk)
        session.flush()
        session.add(
            ChunkEmbedding(
                chunk_id=chunk.id,
                knowledge_base_id=uuid.UUID(kb_id),
                provider_key="test_provider",
                model_key="embed_default",
                model_name="test-embed",
                api_base_url="http://example.test/v1",
                embedding_version=1,
                vector_dim=8,
                embedding=[1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
                is_active=True,
            )
        )
        session.commit()
    finally:
        session.close()

    with client.stream(
        "POST",
        "/api/chat/stream",
        json={"conversation_id": conversation_id, "content": "差旅审批需要谁确认？"},
    ) as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())

    assert "event: message_start" in body
    assert "event: token" in body
    assert "event: citation" in body
    assert "event: message_end" in body
    assert "[S1]" in body
    assert "\"document_title\": \"travel-policy.pdf\"" in body

    session = get_session_factory()()
    try:
        messages = list(session.query(Message).all())
        citations = list(session.query(Citation).all())
        logs = list(session.query(RetrievalLog).all())

        assert len(messages) == 2
        assert len(citations) == 1
        assert len(logs) == 1
        assert citations[0].source_id == "S1"
    finally:
        session.close()

from __future__ import annotations

import uuid

from app.db.session import get_session_factory
from app.models import Chunk, Citation, Message
from app.services.chat import ChatService


def test_chat_service_creates_unique_citations_from_answer(stage1_test_env) -> None:
    session = get_session_factory()()
    try:
        chunk = Chunk(
            knowledge_base_id=uuid.uuid4(),
            document_id=uuid.uuid4(),
            chunk_index=0,
            page_no=1,
            section_path=[],
            char_start=0,
            char_end=12,
            token_count=4,
            content="审批需要负责人确认。",
            content_preview="审批需要负责人确认。",
            source_label="制度-P1",
            content_hash="citation-hash",
            block_type="paragraph",
        )
        session.add(chunk)
        session.flush()

        message = Message(
            conversation_id=uuid.uuid4(),
            role="assistant",
            status="completed",
            content="请参考制度 [S1]，重复引用仍然是 [S1]。",
        )
        session.add(message)
        session.flush()

        retrieved = [
            type(
                "RetrievedChunkStub",
                (),
                {"source_id": "S1", "chunk": chunk, "score": 0.98},
            )()
        ]

        service = ChatService.__new__(ChatService)
        citations = service._create_citations(session, message, retrieved)
        session.flush()

        assert len(citations) == 1
        assert citations[0].source_id == "S1"
        assert session.query(Citation).count() == 1
    finally:
        session.close()

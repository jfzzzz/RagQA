from __future__ import annotations

import uuid

from app.db.session import get_session_factory
from app.models import Chunk, ChunkEmbedding, Conversation, ConversationScope, KnowledgeBase
from app.core.settings import get_settings
from app.services.retrieval import DenseRetrievalService, get_dense_retrieval_service


def test_dense_retrieval_scopes_to_conversation_knowledge_base(stage1_test_env) -> None:
    session = get_session_factory()()
    try:
        kb_a = KnowledgeBase(name="kb_a", description=None, status="active")
        kb_b = KnowledgeBase(name="kb_b", description=None, status="active")
        session.add_all([kb_a, kb_b])
        session.flush()

        chunk_a = Chunk(
            knowledge_base_id=kb_a.id,
            document_id=uuid.uuid4(),
            chunk_index=0,
            page_no=1,
            section_path=[],
            char_start=0,
            char_end=10,
            token_count=2,
            content="alpha policy",
            content_preview="alpha policy",
            source_label="A-1",
            content_hash="hash-a",
            block_type="paragraph",
        )
        chunk_b = Chunk(
            knowledge_base_id=kb_b.id,
            document_id=uuid.uuid4(),
            chunk_index=0,
            page_no=1,
            section_path=[],
            char_start=0,
            char_end=10,
            token_count=2,
            content="beta policy",
            content_preview="beta policy",
            source_label="B-1",
            content_hash="hash-b",
            block_type="paragraph",
        )
        session.add_all([chunk_a, chunk_b])
        session.flush()

        session.add_all(
            [
                ChunkEmbedding(
                    chunk_id=chunk_a.id,
                    knowledge_base_id=kb_a.id,
                    provider_key="test_provider",
                    model_key="embed_default",
                    model_name="test-embed",
                    api_base_url="http://example.test/v1",
                    embedding_version=1,
                    vector_dim=3,
                    embedding=[1.0, 0.0, 0.0],
                    is_active=True,
                ),
                ChunkEmbedding(
                    chunk_id=chunk_b.id,
                    knowledge_base_id=kb_b.id,
                    provider_key="test_provider",
                    model_key="embed_default",
                    model_name="test-embed",
                    api_base_url="http://example.test/v1",
                    embedding_version=1,
                    vector_dim=3,
                    embedding=[0.0, 1.0, 0.0],
                    is_active=True,
                ),
            ]
        )

        conversation = Conversation()
        conversation.scopes.append(ConversationScope(knowledge_base_id=kb_a.id, is_active=True))
        session.add(conversation)
        session.commit()

        service = get_dense_retrieval_service()
        results = service.retrieve(
            session,
            conversation_id=conversation.id,
            query_text="alpha question",
            query_embedding=[1.0, 0.0, 0.0],
            top_k=5,
        )

        assert len(results) == 1
        assert results[0].chunk.id == chunk_a.id
        assert results[0].chunk.knowledge_base_id == kb_a.id
    finally:
        session.close()


def test_dense_retrieval_uses_active_chunk_embedding_model_for_query(stage1_test_env) -> None:
    session = get_session_factory()()
    try:
        kb = KnowledgeBase(name="kb_model_select", description=None, status="active")
        session.add(kb)
        session.flush()

        chunk = Chunk(
            knowledge_base_id=kb.id,
            document_id=uuid.uuid4(),
            chunk_index=0,
            page_no=1,
            section_path=[],
            char_start=0,
            char_end=10,
            token_count=2,
            content="alpha policy",
            content_preview="alpha policy",
            source_label="A-1",
            content_hash="hash-model-select",
            block_type="paragraph",
        )
        session.add(chunk)
        session.flush()

        session.add(
            ChunkEmbedding(
                chunk_id=chunk.id,
                knowledge_base_id=kb.id,
                provider_key="local_provider",
                model_key="kb_embed_v2",
                model_name="local-embed",
                api_base_url="http://127.0.0.1:9999/v1",
                embedding_version=2,
                vector_dim=3,
                embedding=[1.0, 0.0, 0.0],
                is_active=True,
            )
        )

        conversation = Conversation()
        conversation.scopes.append(ConversationScope(knowledge_base_id=kb.id, is_active=True))
        session.add(conversation)
        session.commit()

        calls: list[str | None] = []

        class FakeEmbeddingService:
            def embed_texts(self, texts: list[str], *, model_key: str | None = None):
                calls.append(model_key)
                return object(), [[1.0, 0.0, 0.0]]

        service = DenseRetrievalService(get_settings(), FakeEmbeddingService())
        results = service.retrieve(
            session,
            conversation_id=conversation.id,
            query_text="alpha question",
            top_k=5,
        )

        assert len(results) == 1
        assert calls == ["kb_embed_v2"]
    finally:
        session.close()

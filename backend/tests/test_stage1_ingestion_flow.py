from __future__ import annotations

import time
import uuid

import httpx
from fastapi.testclient import TestClient

from app.core.settings import get_settings
from app.db.session import get_session_factory
from app.models import Chunk, ChunkEmbedding
from app.main import create_app
from app.providers.embedding import EmbeddingService
from app.providers.models import ResolvedEmbeddingModel


def test_stage1_upload_to_indexing_closed_loop(stage1_test_env) -> None:
    client = TestClient(create_app())

    kb_response = client.post(
        "/api/knowledge-bases",
        json={"name": "kb_flow", "description": "integration"},
    )
    assert kb_response.status_code == 201
    kb_payload = kb_response.json()
    assert kb_payload["code"] == 0
    kb_id = kb_payload["data"]["id"]

    doc_response = client.post(
        "/api/documents",
        data={"knowledge_base_id": kb_id},
        files={"file": ("notes.txt", b"hello world\n\nthis is a test document.", "text/plain")},
    )
    assert doc_response.status_code == 202
    doc_payload = doc_response.json()
    assert doc_payload["code"] == 0
    document_id = uuid.UUID(doc_payload["data"]["document_id"])
    job_id = uuid.UUID(doc_payload["data"]["job_id"])

    job_status = None
    for _ in range(50):
        job_response = client.get(f"/api/jobs/{job_id}")
        assert job_response.status_code == 200
        job_payload = job_response.json()
        assert job_payload["code"] == 0
        job_status = job_payload["data"]["status"]
        if job_status == "completed":
            break
        time.sleep(0.05)

    assert job_status == "completed"

    doc_get = client.get(f"/api/documents/{document_id}")
    assert doc_get.status_code == 200
    doc_state_payload = doc_get.json()
    assert doc_state_payload["code"] == 0
    doc_state = doc_state_payload["data"]
    assert doc_state["parse_status"] == "completed"
    assert doc_state["index_status"] == "completed"

    session = get_session_factory()()
    try:
        chunks = list(session.query(Chunk).filter(Chunk.document_id == document_id).all())
        assert len(chunks) >= 1

        embeddings = (
            session.query(ChunkEmbedding)
            .filter(ChunkEmbedding.chunk_id.in_([chunk.id for chunk in chunks]))
            .all()
        )
        assert len(embeddings) == len(chunks)
        assert embeddings[0].vector_dim == 8
    finally:
        session.close()


def test_embedding_service_sends_encoding_format_for_remote_provider(monkeypatch) -> None:
    captured: dict[str, object] = {}

    class FakeLoader:
        def resolve_embedding_model(self, model_key=None):
            return ResolvedEmbeddingModel(
                model_key="embed_default",
                provider_key="compatible_embed",
                endpoint="embeddings",
                model_name="Qwen/Qwen3-Embedding-8B",
                base_url="https://api-inference.modelscope.cn/v1",
                api_key_env="COMPAT_EMBED_API_KEY",
                api_key_configured=True,
                timeout_seconds=30,
                dimensions=1536,
                batch_size=32,
            )

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, object]:
            return {"data": [{"index": 0, "embedding": [0.1, 0.2, 0.3]}]}

    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb) -> None:
            return None

        def post(self, url, *, headers=None, json=None):
            captured["url"] = url
            captured["headers"] = headers
            captured["json"] = json
            return FakeResponse()

    settings = get_settings()
    service = EmbeddingService(settings, FakeLoader())

    monkeypatch.setattr(type(settings), "get_env_value", lambda self, key: "test-secret")
    monkeypatch.setattr(httpx, "Client", FakeClient)

    _, embeddings = service.embed_texts(["hello"])

    assert embeddings == [[0.1, 0.2, 0.3]]
    assert captured["json"]["encoding_format"] == "float"

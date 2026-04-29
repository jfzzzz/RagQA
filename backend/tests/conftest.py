from __future__ import annotations

import textwrap
import uuid
from pathlib import Path

import pytest


def _backend_tmp_dir() -> Path:
    backend_dir = Path(__file__).resolve().parents[1]
    tmp_dir = backend_dir / ".tmp" / "pytest"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    return tmp_dir


def _write_test_ai_config(tmp_dir: Path) -> Path:
    config_path = tmp_dir / "ai_test.yaml"
    config_path.write_text(
        textwrap.dedent(
            """
            defaults:
              llm_model_key: chat_default
              embedding_model_key: embed_default
              retrieval_profile_key: default_dense

            providers:
              test_provider:
                api_style: openai
                api_key_env: TEST_API_KEY
                base_url: http://example.test/v1
                timeout_seconds: 5
                supported_endpoints:
                  - embeddings
                  - responses

            llm_models:
              chat_default:
                provider_key: test_provider
                endpoint: responses
                model_name: test-llm
                temperature: 0.2
                max_output_tokens: 64

            embedding_models:
              embed_default:
                provider_key: test_provider
                endpoint: embeddings
                model_name: test-embed
                dimensions: 8
                batch_size: 8
            """
        ).strip()
        + "\n",
        encoding="utf-8",
    )
    return config_path


@pytest.fixture()
def stage1_test_env(monkeypatch: pytest.MonkeyPatch) -> dict[str, Path | str]:
    """
    Stage 1 tests run against a local SQLite DB and a minimal AI config file,
    so they don't need external services.
    """
    tmp_dir = _backend_tmp_dir()
    db_path = tmp_dir / f"stage1_{uuid.uuid4().hex}.db"
    uploads_dir = tmp_dir / f"uploads_{uuid.uuid4().hex}"
    ai_dir = tmp_dir / f"ai_{uuid.uuid4().hex}"
    ai_dir.mkdir(parents=True, exist_ok=True)
    ai_config_path = _write_test_ai_config(ai_dir)

    db_url = f"sqlite+pysqlite:///{db_path.as_posix()}"

    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("AI_CONFIG_FILE", str(ai_config_path))
    monkeypatch.setenv("STORAGE_LOCAL_PATH", str(uploads_dir))
    monkeypatch.setenv("ALLOWED_FILE_EXTENSIONS", "pdf,docx,md,txt")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("COMPAT_LLM_API_KEY", raising=False)
    monkeypatch.delenv("COMPAT_EMBED_API_KEY", raising=False)
    monkeypatch.delenv("TEST_API_KEY", raising=False)

    from app.core.settings import get_settings
    from app.db.session import get_engine, get_session_factory
    from app.providers.embedding import get_embedding_service
    from app.providers.loader import get_ai_config_loader
    from app.services.documents import get_document_ingestion_service
    from app.services.jobs import get_job_service
    from app.services.knowledge_bases import get_knowledge_base_service
    from app.services.storage import get_storage_service

    get_settings.cache_clear()
    get_engine.cache_clear()
    get_session_factory.cache_clear()
    get_ai_config_loader.cache_clear()
    get_embedding_service.cache_clear()
    get_document_ingestion_service.cache_clear()
    get_job_service.cache_clear()
    get_knowledge_base_service.cache_clear()
    get_storage_service.cache_clear()

    from app.db.base import Base

    engine = get_engine()
    Base.metadata.create_all(engine)

    return {
        "tmp_dir": tmp_dir,
        "db_path": db_path,
        "uploads_dir": uploads_dir,
        "ai_config_path": ai_config_path,
        "db_url": db_url,
    }

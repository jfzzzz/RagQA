from __future__ import annotations

import textwrap
import uuid
from pathlib import Path

import pytest

from app.core.settings import Settings, get_settings
from app.providers.loader import AIConfigLoader, get_ai_config_loader
from app.services.llm import LLMService


def _make_tmp_file(prefix: str, suffix: str) -> Path:
    tmp_dir = Path(__file__).resolve().parents[1] / ".tmp" / "pytest"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    return tmp_dir / f"{prefix}_{uuid.uuid4().hex}{suffix}"


def test_ai_config_loader_reads_defaults() -> None:
    get_settings.cache_clear()
    get_ai_config_loader.cache_clear()
    settings = get_settings()
    loader = get_ai_config_loader()
    config = loader.load()

    assert settings.ai_config_file.exists()
    assert config.defaults.llm_model_key == "chat_default"
    assert config.defaults.embedding_model_key == "embed_default"
    assert "openai" in config.providers


def test_ai_config_loader_rejects_unsupported_llm_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    tmp_dir = Path(__file__).resolve().parents[1] / ".tmp" / "pytest"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    config_path = tmp_dir / f"ai_invalid_{uuid.uuid4().hex}.yaml"
    config_path.write_text(
        textwrap.dedent(
            """
            defaults:
              llm_model_key: chat_default
              embedding_model_key: embed_default
              retrieval_profile_key: default_dense

            providers:
              incompatible_llm:
                api_style: openai
                api_key_env: TEST_LLM_API_KEY
                base_url: http://example.test/v1
                timeout_seconds: 5
                supported_endpoints:
                  - chat_completions

            llm_models:
              chat_default:
                provider_key: incompatible_llm
                endpoint: responses
                model_name: test-llm
                temperature: 0.2
                max_output_tokens: 64

            embedding_models:
              embed_default:
                provider_key: incompatible_llm
                endpoint: embeddings
                model_name: test-embed
                dimensions: 8
                batch_size: 8
            """
        ).strip()
        + "\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("AI_CONFIG_FILE", str(config_path))
    get_settings.cache_clear()
    get_ai_config_loader.cache_clear()

    loader = get_ai_config_loader()
    with pytest.raises(ValueError, match="responses"):
        loader.resolve_llm_model()

    get_settings.cache_clear()
    get_ai_config_loader.cache_clear()


def test_ai_config_loader_reads_provider_api_key_from_env_file(monkeypatch: pytest.MonkeyPatch) -> None:
    env_path = _make_tmp_file("env_loader", ".env")
    env_path.write_text("COMPAT_LLM_API_KEY=test-secret\n", encoding="utf-8")

    config_path = _make_tmp_file("ai_loader", ".yaml")
    config_path.write_text(
        textwrap.dedent(
            """
            defaults:
              llm_model_key: chat_default
              embedding_model_key: embed_default
              retrieval_profile_key: default_dense

            providers:
              compatible_llm:
                api_style: openai
                api_key_env: COMPAT_LLM_API_KEY
                base_url: http://example.test/v1
                timeout_seconds: 5
                supported_endpoints:
                  - chat_completions

            llm_models:
              chat_default:
                provider_key: compatible_llm
                endpoint: chat_completions
                model_name: test-llm
                temperature: 0.2
                max_output_tokens: 64

            embedding_models:
              embed_default:
                provider_key: compatible_llm
                endpoint: embeddings
                model_name: test-embed
                dimensions: 8
                batch_size: 8
            """
        ).strip()
        + "\n",
        encoding="utf-8",
    )

    monkeypatch.delenv("COMPAT_LLM_API_KEY", raising=False)
    settings = Settings(_env_file=env_path, ai_config_file=config_path)
    loader = AIConfigLoader(settings)

    assert loader.resolve_llm_model().api_key_configured is True


def test_llm_service_reads_provider_api_key_from_env_file(monkeypatch: pytest.MonkeyPatch) -> None:
    env_path = _make_tmp_file("env_llm", ".env")
    env_path.write_text("COMPAT_LLM_API_KEY=test-secret\n", encoding="utf-8")

    config_path = _make_tmp_file("ai_llm", ".yaml")
    config_path.write_text(
        textwrap.dedent(
            """
            defaults:
              llm_model_key: chat_default
              embedding_model_key: embed_default
              retrieval_profile_key: default_dense

            providers:
              compatible_llm:
                api_style: openai
                api_key_env: COMPAT_LLM_API_KEY
                base_url: http://example.test/v1
                timeout_seconds: 5
                supported_endpoints:
                  - chat_completions

            llm_models:
              chat_default:
                provider_key: compatible_llm
                endpoint: chat_completions
                model_name: test-llm
                temperature: 0.2
                max_output_tokens: 64

            embedding_models:
              embed_default:
                provider_key: compatible_llm
                endpoint: embeddings
                model_name: test-embed
                dimensions: 8
                batch_size: 8
            """
        ).strip()
        + "\n",
        encoding="utf-8",
    )

    monkeypatch.delenv("COMPAT_LLM_API_KEY", raising=False)
    settings = Settings(_env_file=env_path, ai_config_file=config_path)
    loader = AIConfigLoader(settings)
    service = LLMService(settings, loader)
    captured: dict[str, str] = {}

    def fake_stream_chat_completions(prompt, resolved, api_key: str):
        captured["api_key"] = api_key
        yield "ok"

    monkeypatch.setattr(service, "_stream_chat_completions", fake_stream_chat_completions)

    assert list(service.stream_answer(prompt="hello")) == ["ok"]
    assert captured["api_key"] == "test-secret"

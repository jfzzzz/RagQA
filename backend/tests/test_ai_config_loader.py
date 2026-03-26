from app.core.settings import get_settings
from app.providers.loader import get_ai_config_loader


def test_ai_config_loader_reads_defaults() -> None:
    settings = get_settings()
    loader = get_ai_config_loader()
    config = loader.load()

    assert settings.ai_config_file.exists()
    assert config.defaults.llm_model_key == "chat_default"
    assert config.defaults.embedding_model_key == "embed_default"
    assert "openai" in config.providers

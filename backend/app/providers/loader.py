from __future__ import annotations

from functools import lru_cache

import yaml

from app.core.settings import Settings, get_settings
from app.providers.models import (
    AIConfig,
    ProviderStatus,
    ResolvedEmbeddingModel,
    ResolvedLLMModel,
)


class AIConfigLoader:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def load(self) -> AIConfig:
        config_path = self.settings.ai_config_file
        if not config_path.exists():
            raise FileNotFoundError(f"AI config file not found: {config_path}")

        raw = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        return AIConfig.model_validate(raw)

    def list_provider_statuses(self) -> list[ProviderStatus]:
        config = self.load()
        statuses: list[ProviderStatus] = []

        for provider_key, provider in config.providers.items():
            statuses.append(
                ProviderStatus(
                    provider_key=provider_key,
                    api_style=provider.api_style,
                    base_url=provider.base_url,
                    supported_endpoints=provider.supported_endpoints,
                    api_key_env=provider.api_key_env,
                    api_key_configured=bool(self.settings.get_env_value(provider.api_key_env)),
                )
            )

        return statuses

    def resolve_llm_model(self, model_key: str | None = None) -> ResolvedLLMModel:
        config = self.load()
        target_key = model_key or config.defaults.llm_model_key
        llm_model = config.llm_models[target_key]
        provider = config.providers[llm_model.provider_key]
        if llm_model.endpoint not in provider.supported_endpoints:
            raise ValueError(
                f"LLM model '{target_key}' requests unsupported endpoint '{llm_model.endpoint}' "
                f"for provider '{llm_model.provider_key}'."
            )

        return ResolvedLLMModel(
            model_key=target_key,
            provider_key=llm_model.provider_key,
            endpoint=llm_model.endpoint,
            model_name=llm_model.model_name,
            base_url=provider.base_url,
            api_key_env=provider.api_key_env,
            api_key_configured=bool(self.settings.get_env_value(provider.api_key_env)),
            timeout_seconds=provider.timeout_seconds,
            temperature=llm_model.temperature,
            max_output_tokens=llm_model.max_output_tokens,
        )

    def resolve_embedding_model(self, model_key: str | None = None) -> ResolvedEmbeddingModel:
        config = self.load()
        target_key = model_key or config.defaults.embedding_model_key
        embedding_model = config.embedding_models[target_key]
        provider = config.providers[embedding_model.provider_key]

        return ResolvedEmbeddingModel(
            model_key=target_key,
            provider_key=embedding_model.provider_key,
            endpoint=embedding_model.endpoint,
            model_name=embedding_model.model_name,
            base_url=provider.base_url,
            api_key_env=provider.api_key_env,
            api_key_configured=bool(self.settings.get_env_value(provider.api_key_env)),
            timeout_seconds=provider.timeout_seconds,
            dimensions=embedding_model.dimensions,
            batch_size=embedding_model.batch_size,
        )


@lru_cache(maxsize=1)
def get_ai_config_loader() -> AIConfigLoader:
    return AIConfigLoader(get_settings())

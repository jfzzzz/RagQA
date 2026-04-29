from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class DefaultsConfig(BaseModel):
    llm_model_key: str
    embedding_model_key: str
    retrieval_profile_key: str


class ProviderConfig(BaseModel):
    api_style: str
    api_key_env: str
    base_url: str
    timeout_seconds: int = 60
    supported_endpoints: list[str] = Field(default_factory=list)


class LLMModelConfig(BaseModel):
    provider_key: str
    endpoint: Literal["responses", "chat_completions"]
    model_name: str
    temperature: float = 0.2
    max_output_tokens: int | None = None


class EmbeddingModelConfig(BaseModel):
    provider_key: str
    endpoint: Literal["embeddings"]
    model_name: str
    dimensions: int | None = None
    batch_size: int = 32


class AIConfig(BaseModel):
    defaults: DefaultsConfig
    providers: dict[str, ProviderConfig]
    llm_models: dict[str, LLMModelConfig]
    embedding_models: dict[str, EmbeddingModelConfig]


class ProviderStatus(BaseModel):
    provider_key: str
    api_style: str
    base_url: str
    supported_endpoints: list[str]
    api_key_env: str
    api_key_configured: bool


class ResolvedLLMModel(BaseModel):
    model_key: str
    provider_key: str
    endpoint: str
    model_name: str
    base_url: str
    api_key_env: str
    api_key_configured: bool
    timeout_seconds: int
    temperature: float
    max_output_tokens: int | None = None


class ResolvedEmbeddingModel(BaseModel):
    model_key: str
    provider_key: str
    endpoint: str
    model_name: str
    base_url: str
    api_key_env: str
    api_key_configured: bool
    timeout_seconds: int
    dimensions: int | None = None
    batch_size: int

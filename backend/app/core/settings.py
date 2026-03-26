from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent
DEFAULT_ENV_FILE = PROJECT_ROOT / ".env"
DEFAULT_AI_CONFIG_FILE = PROJECT_ROOT / "config" / "ai.yaml"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(DEFAULT_ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "RagQA Backend"
    app_env: str = "local"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    frontend_origin: str = "http://localhost:5173"

    database_url: str = "postgresql+psycopg://ragqa:ragqa@localhost:5432/ragqa"
    redis_url: str = "redis://localhost:6379/0"

    storage_mode: str = "local"
    storage_local_path: Path = Field(default=PROJECT_ROOT / "data" / "uploads")
    s3_bucket: str = "ragqa-dev"

    ai_config_file: Path = Field(default=DEFAULT_AI_CONFIG_FILE)

    log_level: str = "INFO"
    enable_retrieval_debug: bool = False

    chunk_target_tokens: int = 700
    chunk_overlap_tokens: int = 100
    retrieval_top_k: int = 6
    max_context_tokens: int = 4000
    max_file_size_mb: int = 50
    allowed_file_extensions: str = "pdf,docx,md,txt"

    @field_validator("ai_config_file", "storage_local_path", mode="before")
    @classmethod
    def resolve_project_relative_paths(cls, value: str | Path) -> Path:
        path_value = Path(value)
        if path_value.is_absolute():
            return path_value

        return PROJECT_ROOT / path_value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.core.settings import Settings, get_settings
from app.providers.loader import AIConfigLoader, get_ai_config_loader

router = APIRouter(tags=["health"])


@router.get("/health", summary="Health check")
def health(
    settings: Settings = Depends(get_settings),
    ai_loader: AIConfigLoader = Depends(get_ai_config_loader),
) -> dict[str, Any]:
    ai_check: dict[str, Any] = {
        "config_file": str(settings.ai_config_file),
        "file_exists": settings.ai_config_file.exists(),
        "loaded": False,
        "defaults": None,
        "providers": [],
    }
    status = "ok"

    try:
        config = ai_loader.load()
        ai_check["loaded"] = True
        ai_check["defaults"] = {
            "llm_model_key": config.defaults.llm_model_key,
            "embedding_model_key": config.defaults.embedding_model_key,
            "retrieval_profile_key": config.defaults.retrieval_profile_key,
        }
        ai_check["providers"] = [provider.model_dump() for provider in ai_loader.list_provider_statuses()]
    except Exception as exc:  # pragma: no cover - defensive branch
        status = "degraded"
        ai_check["error"] = str(exc)

    return {
        "status": status,
        "service": settings.app_name,
        "env": settings.app_env,
        "version": "0.1.0",
        "checks": {
            "database": {"configured": bool(settings.database_url)},
            "redis": {"configured": bool(settings.redis_url)},
            "ai_config": ai_check,
        },
    }

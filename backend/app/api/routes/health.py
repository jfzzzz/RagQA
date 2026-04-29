from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from redis import Redis
from sqlalchemy import text

from app.core.settings import Settings, get_settings
from app.db.session import get_engine
from app.providers.loader import AIConfigLoader, get_ai_config_loader

router = APIRouter(tags=["health"])


def _check_database() -> dict[str, Any]:
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"configured": True, "connected": True}
    except Exception as exc:  # pragma: no cover - runtime integration branch
        return {"configured": True, "connected": False, "error": str(exc)}


def _check_redis(settings: Settings) -> dict[str, Any]:
    try:
        client = Redis.from_url(settings.redis_url, decode_responses=True)
        ping = client.ping()
        client.close()
        return {"configured": True, "connected": bool(ping)}
    except Exception as exc:  # pragma: no cover - runtime integration branch
        return {"configured": True, "connected": False, "error": str(exc)}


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

    database_check = _check_database() if settings.database_url else {"configured": False, "connected": False}
    redis_check = _check_redis(settings) if settings.redis_url else {"configured": False, "connected": False}

    if not database_check.get("connected", False) or not redis_check.get("connected", False):
        status = "degraded"

    return {
        "status": status,
        "service": settings.app_name,
        "env": settings.app_env,
        "version": "0.1.0",
        "checks": {
            "database": database_check,
            "redis": redis_check,
            "ai_config": ai_check,
        },
    }

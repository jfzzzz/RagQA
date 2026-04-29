from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.router import api_router
from app.core.exceptions import register_exception_handlers
from app.core.settings import get_settings
from app.middleware.response_envelope import ResponseEnvelopeMiddleware
from app.providers.loader import get_ai_config_loader


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    settings.storage_local_path.mkdir(parents=True, exist_ok=True)
    get_ai_config_loader().load()
    yield


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        lifespan=lifespan,
    )

    register_exception_handlers(app)
    app.add_middleware(ResponseEnvelopeMiddleware)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)
    return app


app = create_app()

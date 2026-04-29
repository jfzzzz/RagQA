from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse

from app.core.settings import get_settings


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
        detail = exc.detail
        message = detail if isinstance(detail, str) else "请求失败"
        return JSONResponse(
            {"code": exc.status_code, "data": None, "msg": message},
            status_code=exc.status_code,
        )

    @app.exception_handler(RequestValidationError)
    async def request_validation_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            {"code": 422, "data": {"errors": exc.errors()}, "msg": "参数校验失败"},
            status_code=422,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
        settings = get_settings()
        message = "服务器内部错误"
        if settings.app_env.lower() in {"local", "dev"}:
            message = f"{message}: {exc}"

        return JSONResponse(
            {"code": 500, "data": None, "msg": message},
            status_code=500,
        )


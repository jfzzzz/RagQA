from __future__ import annotations

from typing import Any

import orjson
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse, StreamingResponse


def _is_json_response(response: Response) -> bool:
    content_type = response.headers.get("content-type", "")
    return "application/json" in content_type or "+json" in content_type


def _looks_like_envelope(payload: Any) -> bool:
    return isinstance(payload, dict) and set(payload.keys()) == {"code", "data", "msg"}


class ResponseEnvelopeMiddleware(BaseHTTPMiddleware):
    """Wrap successful `/api/*` JSON responses into `{code, data, msg}`."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)

        if not request.url.path.startswith("/api"):
            return response

        if response.status_code >= 400:
            return response

        if isinstance(response, StreamingResponse):
            return response

        if not _is_json_response(response):
            return response

        body = b""
        async for chunk in response.body_iterator:
            body += chunk

        try:
            payload = None if not body else orjson.loads(body)
        except Exception:
            # Response declared JSON but isn't parseable; preserve original body.
            return Response(
                content=body,
                status_code=response.status_code,
                headers={k: v for k, v in response.headers.items() if k.lower() != "content-length"},
                media_type=response.media_type,
                background=response.background,
            )

        if _looks_like_envelope(payload):
            wrapped = payload
        else:
            wrapped = {"code": 0, "data": payload, "msg": "ok"}

        return JSONResponse(
            wrapped,
            status_code=response.status_code,
            headers={k: v for k, v in response.headers.items() if k.lower() != "content-length"},
            background=response.background,
        )


from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.db.session import get_db_session
from app.schemas.chat import ChatStreamRequest
from app.services.chat import ChatService, get_chat_service

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("/stream")
def stream_chat(
    payload: ChatStreamRequest,
    session: Session = Depends(get_db_session),
    service: ChatService = Depends(get_chat_service),
) -> StreamingResponse:
    try:
        stream = service.stream_chat(session, payload)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return StreamingResponse(stream, media_type="text/event-stream")

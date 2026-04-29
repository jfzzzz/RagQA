from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.settings import Settings, get_settings
from app.db.session import get_db_session
from app.models import ChunkEmbedding
from app.schemas.retrieval import RetrievalDebugRequest, RetrievalDebugResponse, ChunkDebugInfo
from app.services.retrieval import DenseRetrievalService, get_dense_retrieval_service

router = APIRouter(prefix="/api/retrieval", tags=["retrieval"])


@router.post("/debug", response_model=RetrievalDebugResponse)
def debug_retrieval(
    payload: RetrievalDebugRequest,
    session: Session = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
    retrieval_service: DenseRetrievalService = Depends(get_dense_retrieval_service),
) -> RetrievalDebugResponse:
    if not settings.enable_retrieval_debug:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Retrieval debug is disabled.",
        )

    model_key, model_name, results, query_embedding = retrieval_service.debug_retrieve(
        session,
        knowledge_base_id=payload.knowledge_base_id,
        query_text=payload.query,
        top_k=payload.top_k,
        include_embeddings=payload.include_embeddings,
    )

    # 若 include_embeddings，从 DB 查询每个 chunk 的完整 embedding
    chunk_embeddings_map: dict = {}
    if payload.include_embeddings:
        chunk_ids = [result.chunk.id for result in results]
        if chunk_ids:
            stmt = select(ChunkEmbedding).where(
                ChunkEmbedding.chunk_id.in_(chunk_ids),
                ChunkEmbedding.is_active.is_(True),
            )
            for emb in session.scalars(stmt):
                chunk_embeddings_map[emb.chunk_id] = emb.embedding

    chunks = [
        ChunkDebugInfo(
            chunk_id=result.chunk.id,
            source_label=result.chunk.source_label,
            content_preview=result.chunk.content_preview,
            score=round(result.score, 4),
            token_count=result.chunk.token_count,
            embedding=chunk_embeddings_map.get(result.chunk.id) if payload.include_embeddings else None,
        )
        for result in results
    ]

    context_parts = []
    for index, result in enumerate(results, start=1):
        context_parts.append(
            f"[S{index}]\n"
            f"来源：{result.chunk.source_label}\n"
            f"内容：{result.chunk.content}"
        )
    context_text = "\n\n".join(context_parts) if context_parts else "无可用来源。"

    return RetrievalDebugResponse(
        query=payload.query,
        embedding_model=model_name,
        query_embedding_model_key=model_key,
        query_embedding=query_embedding,
        chunks=chunks,
        context_text=context_text,
    )
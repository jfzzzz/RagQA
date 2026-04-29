from __future__ import annotations

from functools import lru_cache
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.settings import Settings, get_settings
from app.models import KnowledgeBase, RetrievalProfile
from app.providers.loader import AIConfigLoader, get_ai_config_loader
from app.schemas.knowledge_base import KnowledgeBaseCreate


class KnowledgeBaseService:
    def __init__(self, settings: Settings, ai_loader: AIConfigLoader) -> None:
        self.settings = settings
        self.ai_loader = ai_loader

    def list_knowledge_bases(self, session: Session) -> list[KnowledgeBase]:
        return list(session.scalars(select(KnowledgeBase).order_by(KnowledgeBase.created_at.desc())))

    def get_knowledge_base(self, session: Session, knowledge_base_id: UUID) -> KnowledgeBase | None:
        return session.get(KnowledgeBase, knowledge_base_id)

    def create_knowledge_base(self, session: Session, payload: KnowledgeBaseCreate) -> KnowledgeBase:
        self.ensure_default_retrieval_profile(session)

        knowledge_base = KnowledgeBase(
            name=payload.name.strip(),
            description=payload.description.strip() if payload.description else None,
        )
        session.add(knowledge_base)
        session.commit()
        session.refresh(knowledge_base)
        return knowledge_base

    def ensure_default_retrieval_profile(self, session: Session) -> RetrievalProfile:
        config = self.ai_loader.load()
        profile = session.scalar(
            select(RetrievalProfile).where(
                RetrievalProfile.profile_key == config.defaults.retrieval_profile_key,
            )
        )
        if profile is not None:
            return profile

        profile = RetrievalProfile(
            profile_key=config.defaults.retrieval_profile_key,
            name="Default Dense",
            embedding_model_key=config.defaults.embedding_model_key,
            top_k=self.settings.retrieval_top_k,
            use_hybrid=False,
            use_rerank=False,
            max_context_tokens=self.settings.max_context_tokens,
            is_default=True,
        )
        session.add(profile)
        session.flush()
        return profile


@lru_cache(maxsize=1)
def get_knowledge_base_service() -> KnowledgeBaseService:
    return KnowledgeBaseService(get_settings(), get_ai_config_loader())

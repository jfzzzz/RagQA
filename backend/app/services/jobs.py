from __future__ import annotations

from functools import lru_cache
from uuid import UUID

from sqlalchemy.orm import Session

from app.models import Job


class JobService:
    def get_job(self, session: Session, job_id: UUID) -> Job | None:
        return session.get(Job, job_id)


@lru_cache(maxsize=1)
def get_job_service() -> JobService:
    return JobService()

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


# Import ORM models so Alembic metadata includes Stage 1 tables.
from app.models import *  # noqa: F401,F403,E402

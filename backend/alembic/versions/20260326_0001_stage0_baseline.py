"""stage0 baseline

Revision ID: 20260326_0001
Revises:
Create Date: 2026-03-26 00:01:00
"""
from __future__ import annotations

from alembic import op


# revision identifiers, used by Alembic.
revision = "20260326_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Stage 0 baseline revision. Actual domain tables start in Stage 1.
    op.execute("SELECT 1")


def downgrade() -> None:
    op.execute("SELECT 1")

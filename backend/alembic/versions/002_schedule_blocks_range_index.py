"""Index schedule_blocks by time range for availability lookups.

Revision ID: 002_blocks_range
Revises: 001_initial
Create Date: 2026-12-02

"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "002_blocks_range"
down_revision: str | None = "001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_schedule_blocks_range
        ON schedule_blocks (start_at, end_at)
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_schedule_blocks_range")

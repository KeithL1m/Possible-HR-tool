"""attendance sweep status on organizations

Revision ID: 0008
Revises: 0007
Create Date: 2026-10-09

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "organizations", sa.Column("last_swept_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "organizations", sa.Column("last_swept_flagged_count", sa.Integer(), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("organizations", "last_swept_flagged_count")
    op.drop_column("organizations", "last_swept_at")

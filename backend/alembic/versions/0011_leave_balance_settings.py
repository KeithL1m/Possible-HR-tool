"""leave balance org settings

Revision ID: 0011
Revises: 0010
Create Date: 2026-10-15

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column("vacation_days_per_year", sa.Integer(), nullable=False, server_default="15"),
    )
    op.add_column(
        "organizations",
        sa.Column("sick_days_per_year", sa.Integer(), nullable=False, server_default="7"),
    )


def downgrade() -> None:
    op.drop_column("organizations", "sick_days_per_year")
    op.drop_column("organizations", "vacation_days_per_year")

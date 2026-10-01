"""employee personal info fields

Revision ID: 0005
Revises: 0004
Create Date: 2026-09-30

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("employees", sa.Column("personal_email", sa.String(), nullable=True))
    op.add_column("employees", sa.Column("phone_number", sa.String(), nullable=True))
    op.add_column("employees", sa.Column("address", sa.String(), nullable=True))
    op.add_column("employees", sa.Column("date_of_birth", sa.Date(), nullable=True))
    op.add_column("employees", sa.Column("emergency_contact_name", sa.String(), nullable=True))
    op.add_column("employees", sa.Column("emergency_contact_phone", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("employees", "emergency_contact_phone")
    op.drop_column("employees", "emergency_contact_name")
    op.drop_column("employees", "date_of_birth")
    op.drop_column("employees", "address")
    op.drop_column("employees", "phone_number")
    op.drop_column("employees", "personal_email")

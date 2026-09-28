"""overtime request/approval workflow

Revision ID: 0003
Revises: 0002
Create Date: 2026-09-25

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "overtime_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "org_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id"),
            nullable=False,
        ),
        sa.Column(
            "employee_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("employees.id"),
            nullable=False,
        ),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("expected_hours", sa.Float(), nullable=False),
        sa.Column("reason", sa.String(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("pending", "approved", "rejected", name="overtime_request_status"),
            nullable=False,
        ),
        sa.Column(
            "decided_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True
        ),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_overtime_requests_org_id", "overtime_requests", ["org_id"])
    op.create_index("ix_overtime_requests_employee_id", "overtime_requests", ["employee_id"])


def downgrade() -> None:
    op.drop_index("ix_overtime_requests_employee_id", table_name="overtime_requests")
    op.drop_index("ix_overtime_requests_org_id", table_name="overtime_requests")
    op.drop_table("overtime_requests")

    sa.Enum(name="overtime_request_status").drop(op.get_bind(), checkfirst=True)

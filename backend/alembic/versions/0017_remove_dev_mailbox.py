"""remove dev mailbox (sent_emails table)

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-11

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0017"
down_revision: Union[str, None] = "0016"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Dev Mailbox is gone now that real email works — it exposed every live
    # reset/verification/invite token org-wide to any admin, a real security
    # hole once this stops being a single-trusted-admin dev environment.
    op.drop_index("ix_sent_emails_org_id", table_name="sent_emails")
    op.drop_table("sent_emails")


def downgrade() -> None:
    op.create_table(
        "sent_emails",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "org_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id"),
            nullable=False,
        ),
        sa.Column("to_email", sa.String(), nullable=False),
        sa.Column("subject", sa.String(), nullable=False),
        sa.Column("body", sa.String(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_sent_emails_org_id", "sent_emails", ["org_id"])

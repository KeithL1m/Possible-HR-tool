"""configurable leave types

Revision ID: 0012
Revises: 0011
Create Date: 2026-10-15

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0012"
down_revision: Union[str, None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "leave_type_configs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "org_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("organizations.id"),
            nullable=False,
        ),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("default_days_per_year", sa.Integer(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_leave_type_configs_org_id", "leave_type_configs", ["org_id"])

    op.create_table(
        "leave_type_overrides",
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
        sa.Column(
            "leave_type_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("leave_type_configs.id"),
            nullable=False,
        ),
        sa.Column("days_per_year", sa.Integer(), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint(
            "employee_id", "leave_type_id", name="uq_leave_override_employee_type"
        ),
    )
    op.create_index("ix_leave_type_overrides_org_id", "leave_type_overrides", ["org_id"])
    op.create_index(
        "ix_leave_type_overrides_employee_id", "leave_type_overrides", ["employee_id"]
    )
    op.create_index(
        "ix_leave_type_overrides_leave_type_id", "leave_type_overrides", ["leave_type_id"]
    )

    # Seed one leave_type_configs row per org for each of the old fixed
    # types, carrying over whatever numbers that org already had.
    op.execute(
        """
        INSERT INTO leave_type_configs (id, org_id, name, default_days_per_year, created_at)
        SELECT gen_random_uuid(), id, 'Vacation', vacation_days_per_year, now() FROM organizations
        """
    )
    op.execute(
        """
        INSERT INTO leave_type_configs (id, org_id, name, default_days_per_year, created_at)
        SELECT gen_random_uuid(), id, 'Sick', sick_days_per_year, now() FROM organizations
        """
    )
    op.execute(
        """
        INSERT INTO leave_type_configs (id, org_id, name, default_days_per_year, created_at)
        SELECT gen_random_uuid(), id, 'Unpaid', NULL, now() FROM organizations
        """
    )

    # New FK column on leave_requests: nullable at first so existing rows
    # can be backfilled, then locked down to not-null.
    op.add_column(
        "leave_requests",
        sa.Column(
            "leave_type_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("leave_type_configs.id"),
            nullable=True,
        ),
    )
    op.execute(
        """
        UPDATE leave_requests lr
        SET leave_type_id = ltc.id
        FROM leave_type_configs ltc
        WHERE ltc.org_id = lr.org_id
          AND ltc.name = INITCAP(lr.leave_type::text)
        """
    )
    op.alter_column("leave_requests", "leave_type_id", nullable=False)
    op.create_index("ix_leave_requests_leave_type_id", "leave_requests", ["leave_type_id"])

    op.drop_column("leave_requests", "leave_type")
    op.execute("DROP TYPE IF EXISTS leave_type")

    # Superseded by leave_type_configs.default_days_per_year.
    op.drop_column("organizations", "vacation_days_per_year")
    op.drop_column("organizations", "sick_days_per_year")


def downgrade() -> None:
    op.add_column(
        "organizations",
        sa.Column(
            "vacation_days_per_year", sa.Integer(), nullable=False, server_default="15"
        ),
    )
    op.add_column(
        "organizations", sa.Column("sick_days_per_year", sa.Integer(), nullable=False, server_default="7")
    )

    op.execute("CREATE TYPE leave_type AS ENUM ('vacation', 'sick', 'unpaid')")
    op.add_column(
        "leave_requests",
        sa.Column(
            "leave_type",
            postgresql.ENUM("vacation", "sick", "unpaid", name="leave_type", create_type=False),
            nullable=True,
        ),
    )
    op.execute(
        """
        UPDATE leave_requests lr
        SET leave_type = LOWER(ltc.name)::leave_type
        FROM leave_type_configs ltc
        WHERE ltc.id = lr.leave_type_id
        """
    )
    op.alter_column("leave_requests", "leave_type", nullable=False)

    op.drop_index("ix_leave_requests_leave_type_id", table_name="leave_requests")
    op.drop_column("leave_requests", "leave_type_id")

    op.drop_index("ix_leave_type_overrides_leave_type_id", table_name="leave_type_overrides")
    op.drop_index("ix_leave_type_overrides_employee_id", table_name="leave_type_overrides")
    op.drop_index("ix_leave_type_overrides_org_id", table_name="leave_type_overrides")
    op.drop_table("leave_type_overrides")

    op.drop_index("ix_leave_type_configs_org_id", table_name="leave_type_configs")
    op.drop_table("leave_type_configs")

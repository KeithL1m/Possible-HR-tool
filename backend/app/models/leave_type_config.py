from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class LeaveTypeConfig(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    """An org-defined leave type (e.g. "Vacation", "Marriage Leave"). Replaces
    the old fixed LeaveType enum so each org can define its own categories —
    see [[deferred_scope_hr_features]] for why (leave policy varies too much
    by country/company to hardcode a fixed set)."""

    __tablename__ = "leave_type_configs"

    name: Mapped[str] = mapped_column(nullable=False)
    # None = unlimited (no allotment to track) — same meaning "unpaid" had
    # as a hardcoded special case before this table existed.
    default_days_per_year: Mapped[int | None] = mapped_column(nullable=True)

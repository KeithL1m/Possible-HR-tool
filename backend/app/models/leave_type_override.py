import uuid

from sqlalchemy import ForeignKey, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class LeaveTypeOverride(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    """A per-employee override of a leave type's default allotment. No row
    for a given (employee, leave_type) pair means "uses the org default" —
    see leave_service.get_balance. Deliberately simpler than a tenure-based
    accrual formula: an admin sets whatever number applies by hand, which
    works for any country's rules without the app needing to know any of
    them (see [[deferred_scope_hr_features]])."""

    __tablename__ = "leave_type_overrides"
    __table_args__ = (
        UniqueConstraint("employee_id", "leave_type_id", name="uq_leave_override_employee_type"),
    )

    employee_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("employees.id"), index=True, nullable=False
    )
    leave_type_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("leave_type_configs.id"), index=True, nullable=False
    )
    # None = unlimited for this employee specifically, same meaning as the
    # config's default_days_per_year.
    days_per_year: Mapped[int | None] = mapped_column(nullable=True)

from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class Organization(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "organizations"

    name: Mapped[str] = mapped_column(nullable=False)
    slug: Mapped[str] = mapped_column(unique=True, nullable=False, index=True)
    overtime_threshold_hours: Mapped[int] = mapped_column(
        nullable=False, default=40, server_default="40"
    )
    # Leave allotments used to live here as two fixed fields (vacation/sick)
    # — moved to LeaveTypeConfig.default_days_per_year so orgs can define
    # their own leave types instead of a hardcoded pair.
    # "Proof of life" for the forgotten-clockout sweep — not audit-logged,
    # since that job runs every 6 hours and would drown out real activity.
    last_swept_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_swept_flagged_count: Mapped[int | None] = mapped_column(nullable=True)

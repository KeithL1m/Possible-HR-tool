import uuid

from sqlalchemy import ForeignKey, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class Department(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "departments"

    name: Mapped[str] = mapped_column(nullable=False)
    # use_alter breaks the departments<->employees FK cycle: SQLAlchemy (and Alembic)
    # create this constraint via a deferred ALTER TABLE once both tables exist.
    manager_employee_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("employees.id", use_alter=True, name="fk_departments_manager_employee_id"),
        nullable=True,
    )

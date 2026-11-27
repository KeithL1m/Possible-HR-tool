import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class TrustedDevice(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    """A browser that completed an MFA challenge with "remember this device"
    checked. Stored hashed, same as recovery codes/reset tokens. Checked at
    the password step of login — a valid, unexpired match lets that login
    skip straight to issuing real tokens without a fresh MFA challenge.

    Deleted (not just left to expire) whenever the account's trust should be
    revoked: logout-everywhere, self-service MFA disable, and the admin MFA
    override all clear every row for the user — otherwise a stolen token
    would keep bypassing MFA even after everything else was revoked."""

    __tablename__ = "trusted_devices"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class MfaRecoveryCode(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    """One single-use recovery code per row, generated at MFA enrollment.
    Stored hashed (same sha256-for-high-entropy-random-strings approach as
    reset/verification tokens) — the plaintext is shown to the user exactly
    once and never persisted."""

    __tablename__ = "mfa_recovery_codes"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    code_hash: Mapped[str] = mapped_column(nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

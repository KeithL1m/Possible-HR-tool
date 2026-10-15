from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class SentEmail(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    """Records every simulated email for the in-app Dev Mailbox (see
    email_service.py). DEV ONLY — delete this model, its table, and the
    Dev Mailbox endpoint/page entirely once a real email provider is wired
    up; it stores live password-reset and email-verification tokens, which
    would be a serious security hole if ever exposed in production."""

    __tablename__ = "sent_emails"

    to_email: Mapped[str] = mapped_column(nullable=False)
    subject: Mapped[str] = mapped_column(nullable=False)
    body: Mapped[str] = mapped_column(nullable=False)

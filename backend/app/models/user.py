from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Enum, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import TenantMixin, TimestampMixin, UUIDPrimaryKeyMixin


class UserRole(StrEnum):
    ADMIN = "admin"
    MANAGER = "manager"
    EMPLOYEE = "employee"


class User(UUIDPrimaryKeyMixin, TenantMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("org_id", "email", name="uq_user_org_email"),)

    email: Mapped[str] = mapped_column(nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(nullable=False)
    # values_callable: SQLAlchemy's Enum defaults to storing the member's .name
    # ("ADMIN"); our Postgres enum type was created with lowercase .value labels
    # ("admin"), matching what the JWT/JSON API already exposes everywhere else.
    role: Mapped[UserRole] = mapped_column(
        Enum(
            UserRole, name="user_role", values_callable=lambda enum_cls: [e.value for e in enum_cls]
        ),
        nullable=False,
        default=UserRole.EMPLOYEE,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # True for accounts created via admin invite (temporary password); the
    # bootstrap admin chooses their own password, so it starts False for them.
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Password reset: token is stored hashed (sha256, not argon2 — it's
    # already a high-entropy random string, so slow hashing is unnecessary
    # overhead), single-use, short expiry. Cleared after a successful reset.
    reset_token_hash: Mapped[str | None] = mapped_column(nullable=True)
    reset_token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Email verification: soft gate — an unverified account can still log in
    # and use the app; this just tracks whether the address was confirmed.
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    email_verification_token_hash: Mapped[str | None] = mapped_column(nullable=True)
    email_verification_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Account lockout: counts consecutive wrong passwords, resets to 0 on a
    # successful login. Once the threshold is hit, locked_until is set and
    # login is rejected until it passes, regardless of which IP is trying.
    failed_login_attempts: Mapped[int] = mapped_column(nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Session revocation: embedded as a claim in every issued access/refresh
    # token. Bumping this invalidates every token issued before the bump, all
    # at once — a blunt "log out everywhere" switch, not per-device tracking.
    token_version: Mapped[int] = mapped_column(nullable=False, default=0)

    # MFA (TOTP). mfa_secret is written/read through encode_mfa_secret()/
    # decode_mfa_secret() in security.py rather than directly, even though
    # those are currently a no-op pass-through — that seam is what lets
    # encryption-at-rest be added later as a one-file change instead of
    # hunting down every place the secret is touched. Set as soon as
    # enrollment starts (before confirmation) so a half-finished enrollment
    # doesn't need a separate "pending" table; mfa_enabled only flips True
    # once the user proves they can generate a valid code.
    mfa_enabled: Mapped[bool] = mapped_column(nullable=False, default=False)
    mfa_secret: Mapped[str | None] = mapped_column(nullable=True)

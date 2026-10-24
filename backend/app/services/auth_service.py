import secrets
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    TokenType,
    create_token,
    decode_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.leave_type_config import LeaveTypeConfig
from app.models.organization import Organization
from app.models.user import User, UserRole
from app.schemas.auth import BootstrapRequest, TokenResponse
from app.services import email_service

RESET_TOKEN_EXPIRY = timedelta(hours=1)
VERIFICATION_TOKEN_EXPIRY = timedelta(hours=1)
LOCKOUT_DURATION = timedelta(minutes=settings.login_lockout_duration_minutes)


def _is_expired(expires_at: datetime) -> bool:
    # SQLite (used in tests) hands back a tz-naive datetime even for a
    # DateTime(timezone=True) column; Postgres hands back a tz-aware one.
    # Treat a naive value as already UTC rather than letting the comparison
    # raise.
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    return expires_at < datetime.now(UTC)


def _issue_token_pair(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_token(
            user_id=user.id,
            org_id=user.org_id,
            role=user.role.value,
            token_type=TokenType.ACCESS,
            must_change_password=user.must_change_password,
            email_verified=user.email_verified,
            token_version=user.token_version,
        ),
        refresh_token=create_token(
            user_id=user.id,
            org_id=user.org_id,
            role=user.role.value,
            token_type=TokenType.REFRESH,
            must_change_password=user.must_change_password,
            email_verified=user.email_verified,
            token_version=user.token_version,
        ),
    )


async def bootstrap_organization(db: AsyncSession, req: BootstrapRequest) -> TokenResponse:
    if req.setup_token != settings.bootstrap_setup_token:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid setup token")

    existing = await db.execute(select(Organization).where(Organization.slug == req.org_slug))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Org slug already taken")

    org = Organization(name=req.org_name, slug=req.org_slug)
    db.add(org)
    await db.flush()  # populate org.id before it's referenced below

    # Sensible starting leave types so a new org isn't stuck with zero until
    # an admin manually adds some — same numbers the old fixed vacation/sick
    # fields used to default to.
    db.add_all(
        [
            LeaveTypeConfig(org_id=org.id, name="Vacation", default_days_per_year=15),
            LeaveTypeConfig(org_id=org.id, name="Sick", default_days_per_year=7),
            LeaveTypeConfig(org_id=org.id, name="Unpaid", default_days_per_year=None),
        ]
    )

    admin = User(
        org_id=org.id,
        email=req.admin_email,
        hashed_password=hash_password(req.admin_password),
        role=UserRole.ADMIN,
    )
    db.add(admin)
    await db.flush()

    verification_token = secrets.token_urlsafe(32)
    admin.email_verification_token_hash = hash_token(verification_token)
    admin.email_verification_expires_at = datetime.now(UTC) + VERIFICATION_TOKEN_EXPIRY

    await db.commit()
    await db.refresh(admin)

    await email_service.send_verification_email(
        db, org_id=org.id, to_email=admin.email, verification_token=verification_token
    )

    return _issue_token_pair(admin)


async def authenticate_user(
    db: AsyncSession, *, org_slug: str, email: str, password: str
) -> TokenResponse:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials"
    )
    locked = HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="Too many failed attempts. Please try again later.",
    )

    org_result = await db.execute(select(Organization).where(Organization.slug == org_slug))
    org = org_result.scalar_one_or_none()
    if org is None:
        raise unauthorized

    user_result = await db.execute(select(User).where(User.org_id == org.id, User.email == email))
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise unauthorized

    if user.locked_until is not None:
        if _is_expired(user.locked_until):
            # Lockout window passed — give them a clean slate rather than
            # instantly re-locking on the next slip.
            user.failed_login_attempts = 0
            user.locked_until = None
        else:
            raise locked

    if not verify_password(password, user.hashed_password):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.login_lockout_threshold:
            user.locked_until = datetime.now(UTC) + LOCKOUT_DURATION
        await db.commit()
        raise unauthorized

    user.failed_login_attempts = 0
    user.locked_until = None
    await db.commit()

    return _issue_token_pair(user)


async def verify_password_for_user(db: AsyncSession, *, user_id: uuid.UUID, password: str) -> None:
    """Re-checks the current user's own password — used for step-up confirmation
    before revealing sensitive data (e.g. an employee's personal info), not for
    login. Raises 401 on mismatch, same as a failed login would."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect password")


async def change_password(
    db: AsyncSession, *, user_id: uuid.UUID, current_password: str, new_password: str
) -> TokenResponse:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(current_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect current password"
        )

    user.hashed_password = hash_password(new_password)
    user.must_change_password = False
    # Changing your password is often a reaction to suspecting unauthorized
    # access — revoke every other existing session as a matter of course,
    # not just this one. The tokens returned below carry the new version.
    user.token_version += 1
    await db.commit()
    await db.refresh(user)

    # Fresh tokens, not just a 204 — must_change_password is baked into the
    # JWT, so the client needs a new token reflecting the cleared flag.
    return _issue_token_pair(user)


async def refresh_access_token(db: AsyncSession, refresh_token: str) -> TokenResponse:
    invalid = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token"
    )
    try:
        claims = decode_token(refresh_token)
    except ValueError as exc:
        raise invalid from exc

    if claims.get("type") != TokenType.REFRESH.value:
        raise invalid

    user_result = await db.execute(
        select(User).where(
            User.id == uuid.UUID(claims["sub"]), User.org_id == uuid.UUID(claims["org_id"])
        )
    )
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise invalid
    if claims.get("token_version", 0) != user.token_version:
        raise invalid

    return _issue_token_pair(user)


async def forgot_password(db: AsyncSession, *, org_slug: str, email: str) -> None:
    """Always returns None with no exception, whether or not the org/email
    exists — the API response must not reveal which is the case."""
    org_result = await db.execute(select(Organization).where(Organization.slug == org_slug))
    org = org_result.scalar_one_or_none()
    if org is None:
        return

    user_result = await db.execute(select(User).where(User.org_id == org.id, User.email == email))
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        return

    reset_token = secrets.token_urlsafe(32)
    user.reset_token_hash = hash_token(reset_token)
    user.reset_token_expires_at = datetime.now(UTC) + RESET_TOKEN_EXPIRY
    await db.commit()

    await email_service.send_password_reset_email(
        db, org_id=org.id, to_email=user.email, reset_token=reset_token
    )


async def reset_password(db: AsyncSession, *, token: str, new_password: str) -> TokenResponse:
    invalid = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token"
    )

    token_hash = hash_token(token)
    result = await db.execute(select(User).where(User.reset_token_hash == token_hash))
    user = result.scalar_one_or_none()
    if (
        user is None
        or user.reset_token_expires_at is None
        or _is_expired(user.reset_token_expires_at)
    ):
        raise invalid

    user.hashed_password = hash_password(new_password)
    user.must_change_password = False
    user.reset_token_hash = None
    user.reset_token_expires_at = None
    # Same reasoning as change_password: a reset is often triggered by a
    # compromised account, so revoke every other existing session too.
    user.token_version += 1
    await db.commit()
    await db.refresh(user)

    return _issue_token_pair(user)


async def logout_everywhere(db: AsyncSession, *, user_id: uuid.UUID) -> None:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    user.token_version += 1
    await db.commit()


async def verify_email(db: AsyncSession, *, token: str) -> TokenResponse:
    invalid = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired verification token"
    )

    token_hash = hash_token(token)
    result = await db.execute(select(User).where(User.email_verification_token_hash == token_hash))
    user = result.scalar_one_or_none()
    if (
        user is None
        or user.email_verification_expires_at is None
        or _is_expired(user.email_verification_expires_at)
    ):
        raise invalid

    user.email_verified = True
    user.email_verification_token_hash = None
    user.email_verification_expires_at = None
    await db.commit()
    await db.refresh(user)

    return _issue_token_pair(user)


async def resend_verification(db: AsyncSession, *, user_id: uuid.UUID) -> None:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.email_verified:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already verified")

    verification_token = secrets.token_urlsafe(32)
    user.email_verification_token_hash = hash_token(verification_token)
    user.email_verification_expires_at = datetime.now(UTC) + VERIFICATION_TOKEN_EXPIRY
    await db.commit()

    await email_service.send_verification_email(
        db, org_id=user.org_id, to_email=user.email, verification_token=verification_token
    )

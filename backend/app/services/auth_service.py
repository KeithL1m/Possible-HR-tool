import secrets
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    TokenType,
    create_mfa_challenge_token,
    create_token,
    decode_mfa_secret,
    decode_token,
    encode_mfa_secret,
    generate_device_trust_token,
    generate_recovery_codes,
    generate_totp_secret,
    hash_password,
    hash_token,
    totp_provisioning_uri,
    verify_password,
    verify_totp_code,
)
from app.models.leave_type_config import LeaveTypeConfig
from app.models.mfa_recovery_code import MfaRecoveryCode
from app.models.organization import Organization
from app.models.trusted_device import TrustedDevice
from app.models.user import User, UserRole
from app.schemas.auth import BootstrapRequest, LoginResponse, TokenResponse
from app.schemas.mfa import MfaConfirmResponse, MfaEnrollResponse, MfaStatusResponse
from app.services import email_service

RESET_TOKEN_EXPIRY = timedelta(hours=1)
VERIFICATION_TOKEN_EXPIRY = timedelta(hours=1)
LOCKOUT_DURATION = timedelta(minutes=settings.login_lockout_duration_minutes)
TRUSTED_DEVICE_EXPIRY = timedelta(days=settings.trusted_device_expire_days)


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


def _check_not_locked(user: User) -> None:
    """Raises 429 if currently locked; otherwise clears an expired lockout
    in memory (caller still needs to commit). Shared between a wrong
    password and a wrong MFA code — both count as a failed login attempt
    against the same account-wide lockout."""
    if user.locked_until is None:
        return
    if _is_expired(user.locked_until):
        user.failed_login_attempts = 0
        user.locked_until = None
    else:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed attempts. Please try again later.",
        )


def _record_failed_attempt(user: User) -> None:
    user.failed_login_attempts += 1
    if user.failed_login_attempts >= settings.login_lockout_threshold:
        user.locked_until = datetime.now(UTC) + LOCKOUT_DURATION


async def _is_device_trusted(db: AsyncSession, *, user: User, token: str | None) -> bool:
    if token is None:
        return False
    result = await db.execute(
        select(TrustedDevice).where(
            TrustedDevice.user_id == user.id,
            TrustedDevice.token_hash == hash_token(token),
        )
    )
    device = result.scalar_one_or_none()
    if device is None:
        return False
    return not _is_expired(device.expires_at)


async def authenticate_user(
    db: AsyncSession,
    *,
    org_slug: str,
    email: str,
    password: str,
    device_trust_token: str | None = None,
) -> LoginResponse:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials"
    )

    org_result = await db.execute(select(Organization).where(Organization.slug == org_slug))
    org = org_result.scalar_one_or_none()
    if org is None:
        raise unauthorized

    user_result = await db.execute(select(User).where(User.org_id == org.id, User.email == email))
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise unauthorized

    _check_not_locked(user)

    if not verify_password(password, user.hashed_password):
        _record_failed_attempt(user)
        await db.commit()
        raise unauthorized

    user.failed_login_attempts = 0
    user.locked_until = None
    await db.commit()

    if user.mfa_enabled and not await _is_device_trusted(db, user=user, token=device_trust_token):
        challenge_token = create_mfa_challenge_token(user_id=user.id, org_id=user.org_id)
        return LoginResponse(mfa_required=True, mfa_challenge_token=challenge_token)

    tokens = _issue_token_pair(user)
    return LoginResponse(
        mfa_required=False, access_token=tokens.access_token, refresh_token=tokens.refresh_token
    )


async def verify_mfa_and_login(
    db: AsyncSession, *, challenge_token: str, code: str, remember_device: bool = False
) -> TokenResponse:
    invalid = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired code"
    )
    try:
        claims = decode_token(challenge_token)
    except ValueError as exc:
        raise invalid from exc
    if claims.get("type") != TokenType.MFA_CHALLENGE.value:
        raise invalid

    user_result = await db.execute(
        select(User).where(
            User.id == uuid.UUID(claims["sub"]), User.org_id == uuid.UUID(claims["org_id"])
        )
    )
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active or not user.mfa_enabled or user.mfa_secret is None:
        raise invalid

    _check_not_locked(user)

    code_ok = verify_totp_code(decode_mfa_secret(user.mfa_secret), code)
    if not code_ok:
        code_ok = await _try_consume_recovery_code(db, user=user, code=code)

    if not code_ok:
        _record_failed_attempt(user)
        await db.commit()
        raise invalid

    user.failed_login_attempts = 0
    user.locked_until = None
    await db.commit()

    tokens = _issue_token_pair(user)
    if remember_device:
        plaintext = generate_device_trust_token()
        db.add(
            TrustedDevice(
                org_id=user.org_id,
                user_id=user.id,
                token_hash=hash_token(plaintext),
                expires_at=datetime.now(UTC) + TRUSTED_DEVICE_EXPIRY,
            )
        )
        await db.commit()
        tokens.device_trust_token = plaintext

    return tokens


async def _try_consume_recovery_code(db: AsyncSession, *, user: User, code: str) -> bool:
    code_hash = hash_token(code.strip())
    result = await db.execute(
        select(MfaRecoveryCode).where(
            MfaRecoveryCode.user_id == user.id,
            MfaRecoveryCode.code_hash == code_hash,
            MfaRecoveryCode.used_at.is_(None),
        )
    )
    recovery_code = result.scalar_one_or_none()
    if recovery_code is None:
        return False
    recovery_code.used_at = datetime.now(UTC)
    return True


async def get_mfa_status(db: AsyncSession, *, user_id: uuid.UUID) -> MfaStatusResponse:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return MfaStatusResponse(mfa_enabled=user.mfa_enabled)


async def enroll_mfa(db: AsyncSession, *, user_id: uuid.UUID) -> MfaEnrollResponse:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.mfa_enabled:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="MFA is already enabled — disable it before re-enrolling",
        )

    secret = generate_totp_secret()
    user.mfa_secret = encode_mfa_secret(secret)
    await db.commit()

    return MfaEnrollResponse(
        secret=secret, otpauth_uri=totp_provisioning_uri(secret, account_email=user.email)
    )


async def confirm_mfa_enrollment(
    db: AsyncSession, *, user_id: uuid.UUID, code: str
) -> MfaConfirmResponse:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or user.mfa_secret is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="No MFA enrollment in progress"
        )

    if not verify_totp_code(decode_mfa_secret(user.mfa_secret), code):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid code")

    user.mfa_enabled = True

    plaintext_codes = generate_recovery_codes()
    for plaintext in plaintext_codes:
        db.add(
            MfaRecoveryCode(
                org_id=user.org_id, user_id=user.id, code_hash=hash_token(plaintext)
            )
        )

    await db.commit()
    return MfaConfirmResponse(recovery_codes=plaintext_codes)


async def disable_mfa(db: AsyncSession, *, user_id: uuid.UUID, password: str) -> None:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect password")

    user.mfa_enabled = False
    user.mfa_secret = None
    await db.execute(delete(MfaRecoveryCode).where(MfaRecoveryCode.user_id == user.id))
    # Trusted devices only mean anything while MFA exists to bypass — clear
    # them so re-enrolling later starts with a clean slate, not stale trust.
    await db.execute(delete(TrustedDevice).where(TrustedDevice.user_id == user.id))
    await db.commit()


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


async def reset_password(db: AsyncSession, *, token: str, new_password: str) -> LoginResponse:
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

    # If MFA is enabled, a password reset must NOT itself grant a full
    # session — otherwise anyone who can trigger/intercept a reset email
    # bypasses the second factor entirely, defeating the point of having it.
    if user.mfa_enabled:
        challenge_token = create_mfa_challenge_token(user_id=user.id, org_id=user.org_id)
        return LoginResponse(mfa_required=True, mfa_challenge_token=challenge_token)

    tokens = _issue_token_pair(user)
    return LoginResponse(
        mfa_required=False, access_token=tokens.access_token, refresh_token=tokens.refresh_token
    )


async def logout_everywhere(db: AsyncSession, *, user_id: uuid.UUID) -> None:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    user.token_version += 1
    # Otherwise a stolen trust token would keep skipping MFA even after
    # every other session has been revoked.
    await db.execute(delete(TrustedDevice).where(TrustedDevice.user_id == user.id))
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

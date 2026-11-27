import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from uuid import UUID

import pyotp
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


class TokenType(StrEnum):
    ACCESS = "access"
    REFRESH = "refresh"
    # Issued after a correct password when MFA is enabled — proves the
    # password step passed without granting any real access. Short-lived;
    # only POST /auth/mfa/verify accepts it.
    MFA_CHALLENGE = "mfa_challenge"


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def hash_token(token: str) -> str:
    """Hash a high-entropy random token (reset/verification). sha256 is fine
    here, unlike passwords, since the input already has enough entropy that
    a slow hash buys nothing."""
    return hashlib.sha256(token.encode()).hexdigest()


def create_token(
    *,
    user_id: UUID,
    org_id: UUID,
    role: str,
    token_type: TokenType,
    must_change_password: bool = False,
    email_verified: bool = False,
    token_version: int = 0,
) -> str:
    now = datetime.now(UTC)
    if token_type is TokenType.ACCESS:
        expire = now + timedelta(minutes=settings.access_token_expire_minutes)
    else:
        expire = now + timedelta(days=settings.refresh_token_expire_days)

    payload = {
        "sub": str(user_id),
        "org_id": str(org_id),
        "role": role,
        "type": token_type.value,
        "must_change_password": must_change_password,
        "email_verified": email_verified,
        "token_version": token_version,
        "iat": now,
        "exp": expire,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_mfa_challenge_token(*, user_id: UUID, org_id: UUID) -> str:
    """A narrow, short-lived ticket proving the password step of login
    passed — carries none of the session claims a real access token does,
    and get_current_claims already rejects anything whose `type` isn't
    `access`, so this can never be used as a substitute for real auth."""
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "org_id": str(org_id),
        "type": TokenType.MFA_CHALLENGE.value,
        "iat": now,
        "exp": now + timedelta(minutes=settings.mfa_challenge_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise ValueError("Invalid or expired token") from exc


# --- MFA (TOTP) ---------------------------------------------------------

# mfa_secret is passed through these two functions everywhere it's written
# or read, even though they're currently a no-op pass-through — swapping
# them to real encryption (e.g. Fernet) later is then a one-file change
# instead of hunting down every place the column is touched.
def encode_mfa_secret(secret: str) -> str:
    return secret


def decode_mfa_secret(stored: str) -> str:
    return stored


def generate_totp_secret() -> str:
    return pyotp.random_base32()


def totp_provisioning_uri(secret: str, *, account_email: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=account_email, issuer_name="HR Tool")


def verify_totp_code(secret: str, code: str) -> bool:
    # valid_window=1 tolerates the code from one 30s step before/after now,
    # to absorb minor clock drift between the server and the user's device.
    return pyotp.TOTP(secret).verify(code, valid_window=1)


def generate_recovery_codes(count: int = 10) -> list[str]:
    return [f"{secrets.token_hex(4)}-{secrets.token_hex(4)}" for _ in range(count)]


def generate_device_trust_token() -> str:
    """A "remember this device" token, issued only after a real MFA
    challenge succeeds. Stored hashed via hash_token(), same as recovery
    codes and reset tokens."""
    return secrets.token_urlsafe(32)

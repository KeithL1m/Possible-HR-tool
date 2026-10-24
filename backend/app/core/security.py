import hashlib
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from uuid import UUID

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


class TokenType(StrEnum):
    ACCESS = "access"
    REFRESH = "refresh"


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


def decode_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise ValueError("Invalid or expired token") from exc

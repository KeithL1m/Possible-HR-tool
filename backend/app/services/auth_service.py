import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import TokenType, create_token, decode_token, hash_password, verify_password
from app.models.organization import Organization
from app.models.user import User, UserRole
from app.schemas.auth import BootstrapRequest, TokenResponse


def _issue_token_pair(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_token(
            user_id=user.id, org_id=user.org_id, role=user.role.value, token_type=TokenType.ACCESS
        ),
        refresh_token=create_token(
            user_id=user.id, org_id=user.org_id, role=user.role.value, token_type=TokenType.REFRESH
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

    admin = User(
        org_id=org.id,
        email=req.admin_email,
        hashed_password=hash_password(req.admin_password),
        role=UserRole.ADMIN,
    )
    db.add(admin)
    await db.commit()
    await db.refresh(admin)

    return _issue_token_pair(admin)


async def authenticate_user(
    db: AsyncSession, *, org_slug: str, email: str, password: str
) -> TokenResponse:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials"
    )

    org_result = await db.execute(select(Organization).where(Organization.slug == org_slug))
    org = org_result.scalar_one_or_none()
    if org is None:
        raise unauthorized

    user_result = await db.execute(select(User).where(User.org_id == org.id, User.email == email))
    user = user_result.scalar_one_or_none()
    if user is None or not user.is_active or not verify_password(password, user.hashed_password):
        raise unauthorized

    return _issue_token_pair(user)


async def verify_password_for_user(db: AsyncSession, *, user_id: uuid.UUID, password: str) -> None:
    """Re-checks the current user's own password — used for step-up confirmation
    before revealing sensitive data (e.g. an employee's personal info), not for
    login. Raises 401 on mismatch, same as a failed login would."""
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect password")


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

    return _issue_token_pair(user)

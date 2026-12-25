import uuid
from collections.abc import Callable

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import TokenType, decode_token
from app.models.employee import Employee
from app.models.user import User, UserRole

# auto_error=False so a missing header doesn't 401 by itself — the cookie
# (checked first, below) is tried before falling back to this.
bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)


def _extract_access_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    """Accepts the access token from either the httpOnly cookie (new, set
    since the httpOnly-cookies migration's Phase 1) or the Authorization
    header (legacy — still what the current frontend and test suite send
    while Phase 4 of that migration hasn't landed yet), whichever is
    present. Both paths hit the identical signature/expiry check right
    after this, so accepting either doesn't weaken anything; it's just two
    places the same bearer token can arrive from during the transition."""
    cookie_token = request.cookies.get("access_token")
    if cookie_token:
        return cookie_token
    if credentials is not None:
        return credentials.credentials
    raise _unauthorized("Not authenticated")


async def get_current_claims(token: str = Depends(_extract_access_token)) -> dict:
    try:
        claims = decode_token(token)
    except ValueError as exc:
        raise _unauthorized("Invalid or expired token") from exc

    if claims.get("type") != TokenType.ACCESS.value:
        raise _unauthorized("An access token is required for this request")
    return claims


def get_current_org_id(claims: dict = Depends(get_current_claims)) -> uuid.UUID:
    return uuid.UUID(claims["org_id"])


async def get_current_user(
    claims: dict = Depends(get_current_claims),
    db: AsyncSession = Depends(get_db),
) -> User:
    user_id = uuid.UUID(claims["sub"])
    org_id = uuid.UUID(claims["org_id"])

    result = await db.execute(select(User).where(User.id == user_id, User.org_id == org_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise _unauthorized("User not found or inactive")
    if claims.get("token_version", 0) != user.token_version:
        raise _unauthorized("Session has been revoked")
    return user


async def get_current_employee(
    current_user: User = Depends(get_current_user),
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
) -> Employee:
    result = await db.execute(
        select(Employee).where(Employee.user_id == current_user.id, Employee.org_id == org_id)
    )
    employee = result.scalar_one_or_none()
    if employee is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is not linked to an employee record",
        )
    return employee


def require_role(*allowed_roles: UserRole) -> Callable:
    async def _check(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return current_user

    return _check

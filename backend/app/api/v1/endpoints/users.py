import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_org_id, require_role
from app.models.user import User, UserRole
from app.schemas.user import UserCreate, UserRead, UserUpdate
from app.services import user_service

router = APIRouter()

admin_only = require_role(UserRole.ADMIN)


@router.get("", response_model=list[UserRead])
async def list_users(
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(admin_only),
) -> list[UserRead]:
    return await user_service.list_users(db, org_id=org_id)


@router.post("", response_model=UserRead, status_code=201)
async def create_user(
    data: UserCreate,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(admin_only),
) -> UserRead:
    # The temp password is deliberately not returned here — email is now the
    # one place it travels, now that real delivery actually works.
    user, _temporary_password = await user_service.create_user(
        db, org_id=org_id, actor_user_id=current_user.id, data=data
    )
    return user


@router.patch("/{user_id}", response_model=UserRead)
async def update_user(
    user_id: uuid.UUID,
    data: UserUpdate,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(admin_only),
) -> UserRead:
    return await user_service.update_user(
        db, org_id=org_id, actor_user_id=current_user.id, user_id=user_id, data=data
    )


@router.post("/{user_id}/mfa/disable", response_model=UserRead)
async def admin_disable_mfa(
    user_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(admin_only),
) -> UserRead:
    return await user_service.admin_disable_mfa(
        db, org_id=org_id, actor_user_id=current_user.id, user_id=user_id
    )

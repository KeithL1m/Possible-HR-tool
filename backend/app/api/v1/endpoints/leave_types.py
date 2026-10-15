import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_org_id, get_current_user, require_role
from app.models.user import User, UserRole
from app.schemas.leave_type import LeaveTypeCreate, LeaveTypeRead, LeaveTypeUpdate
from app.services import leave_type_service

router = APIRouter()

admin_only = require_role(UserRole.ADMIN)


@router.get("", response_model=list[LeaveTypeRead])
async def list_leave_types(
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> list[LeaveTypeRead]:
    return await leave_type_service.list_leave_types(db, org_id=org_id)


@router.post("", response_model=LeaveTypeRead, status_code=201)
async def create_leave_type(
    data: LeaveTypeCreate,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(admin_only),
) -> LeaveTypeRead:
    return await leave_type_service.create_leave_type(db, org_id=org_id, data=data)


@router.patch("/{leave_type_id}", response_model=LeaveTypeRead)
async def update_leave_type(
    leave_type_id: uuid.UUID,
    data: LeaveTypeUpdate,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(admin_only),
) -> LeaveTypeRead:
    return await leave_type_service.update_leave_type(
        db, org_id=org_id, leave_type_id=leave_type_id, data=data
    )


@router.delete("/{leave_type_id}", status_code=204)
async def delete_leave_type(
    leave_type_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(admin_only),
) -> None:
    await leave_type_service.delete_leave_type(db, org_id=org_id, leave_type_id=leave_type_id)

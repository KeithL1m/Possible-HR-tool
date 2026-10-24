import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_employee, get_current_org_id, get_current_user, require_role
from app.models.employee import Employee
from app.models.user import User, UserRole
from app.schemas.employee import (
    EmployeeCreate,
    EmployeePersonalInfoRead,
    EmployeePersonalInfoUpdate,
    EmployeeRead,
    EmployeeUpdate,
)
from app.schemas.leave_type import LeaveTypeOverrideRead, LeaveTypeOverrideSet
from app.services import employee_service, leave_type_service

router = APIRouter()

write_roles = require_role(UserRole.ADMIN, UserRole.MANAGER)


@router.get("", response_model=list[EmployeeRead])
async def list_employees(
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> list[EmployeeRead]:
    return await employee_service.list_employees(db, org_id=org_id)


@router.get("/me", response_model=EmployeeRead)
async def get_my_employee(employee: Employee = Depends(get_current_employee)) -> EmployeeRead:
    return employee


@router.get("/me/personal-info", response_model=EmployeePersonalInfoRead)
async def get_my_personal_info(
    employee: Employee = Depends(get_current_employee),
    org_id: uuid.UUID = Depends(get_current_org_id),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EmployeePersonalInfoRead:
    return await employee_service.get_personal_info(
        db, org_id=org_id, actor_user_id=current_user.id, employee_id=employee.id
    )


@router.patch("/me/personal-info", response_model=EmployeePersonalInfoRead)
async def update_my_personal_info(
    data: EmployeePersonalInfoUpdate,
    employee: Employee = Depends(get_current_employee),
    org_id: uuid.UUID = Depends(get_current_org_id),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> EmployeePersonalInfoRead:
    return await employee_service.update_personal_info(
        db, org_id=org_id, actor_user_id=current_user.id, employee_id=employee.id, data=data
    )


@router.get("/{employee_id}", response_model=EmployeeRead)
async def get_employee(
    employee_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> EmployeeRead:
    return await employee_service.get_employee(db, org_id=org_id, employee_id=employee_id)


@router.post("", response_model=EmployeeRead, status_code=201)
async def create_employee(
    data: EmployeeCreate,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(write_roles),
) -> EmployeeRead:
    return await employee_service.create_employee(
        db, org_id=org_id, actor_user_id=current_user.id, data=data
    )


@router.patch("/{employee_id}", response_model=EmployeeRead)
async def update_employee(
    employee_id: uuid.UUID,
    data: EmployeeUpdate,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(write_roles),
) -> EmployeeRead:
    return await employee_service.update_employee(
        db, org_id=org_id, actor_user_id=current_user.id, employee_id=employee_id, data=data
    )


@router.get("/{employee_id}/personal-info", response_model=EmployeePersonalInfoRead)
async def get_employee_personal_info(
    employee_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(write_roles),
) -> EmployeePersonalInfoRead:
    return await employee_service.get_personal_info(
        db, org_id=org_id, actor_user_id=current_user.id, employee_id=employee_id
    )


@router.patch("/{employee_id}/personal-info", response_model=EmployeePersonalInfoRead)
async def update_employee_personal_info(
    employee_id: uuid.UUID,
    data: EmployeePersonalInfoUpdate,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(write_roles),
) -> EmployeePersonalInfoRead:
    return await employee_service.update_personal_info(
        db, org_id=org_id, actor_user_id=current_user.id, employee_id=employee_id, data=data
    )


@router.get("/{employee_id}/leave-overrides", response_model=list[LeaveTypeOverrideRead])
async def list_employee_leave_overrides(
    employee_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(write_roles),
) -> list[LeaveTypeOverrideRead]:
    return await leave_type_service.list_employee_overrides(
        db, org_id=org_id, employee_id=employee_id
    )


@router.put("/{employee_id}/leave-overrides/{leave_type_id}", status_code=204)
async def set_employee_leave_override(
    employee_id: uuid.UUID,
    leave_type_id: uuid.UUID,
    data: LeaveTypeOverrideSet,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(write_roles),
) -> None:
    await leave_type_service.set_employee_override(
        db, org_id=org_id, employee_id=employee_id, leave_type_id=leave_type_id, data=data
    )


@router.delete("/{employee_id}/leave-overrides/{leave_type_id}", status_code=204)
async def clear_employee_leave_override(
    employee_id: uuid.UUID,
    leave_type_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(write_roles),
) -> None:
    await leave_type_service.clear_employee_override(
        db, org_id=org_id, employee_id=employee_id, leave_type_id=leave_type_id
    )

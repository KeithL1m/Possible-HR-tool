import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_employee, get_current_org_id, require_role
from app.models.employee import Employee
from app.models.leave_request import LeaveRequestStatus
from app.models.user import User, UserRole
from app.schemas.leave import LeaveBalanceRead, LeaveRequestCreate, LeaveRequestRead
from app.services import leave_service

router = APIRouter()

manager_or_admin = require_role(UserRole.ADMIN, UserRole.MANAGER)


@router.post("", response_model=LeaveRequestRead, status_code=201)
async def create_leave_request(
    data: LeaveRequestCreate,
    org_id: uuid.UUID = Depends(get_current_org_id),
    employee: Employee = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
) -> LeaveRequestRead:
    return await leave_service.create_request(db, org_id=org_id, employee_id=employee.id, data=data)


@router.get("/me", response_model=list[LeaveRequestRead])
async def list_my_leave_requests(
    org_id: uuid.UUID = Depends(get_current_org_id),
    employee: Employee = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
) -> list[LeaveRequestRead]:
    return await leave_service.list_requests(db, org_id=org_id, employee_id=employee.id)


@router.get("/me/balance", response_model=list[LeaveBalanceRead])
async def my_leave_balance(
    org_id: uuid.UUID = Depends(get_current_org_id),
    employee: Employee = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
) -> list[LeaveBalanceRead]:
    return await leave_service.get_all_balances(db, org_id=org_id, employee_id=employee.id)


@router.get("", response_model=list[LeaveRequestRead])
async def list_leave_requests(
    status_filter: LeaveRequestStatus | None = Query(default=None, alias="status"),
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _manager: User = Depends(manager_or_admin),
) -> list[LeaveRequestRead]:
    return await leave_service.list_requests(db, org_id=org_id, status_filter=status_filter)


@router.patch("/{request_id}/approve", response_model=LeaveRequestRead)
async def approve_leave_request(
    request_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    manager: User = Depends(manager_or_admin),
) -> LeaveRequestRead:
    return await leave_service.approve(
        db, org_id=org_id, request_id=request_id, decided_by=manager.id
    )


@router.patch("/{request_id}/reject", response_model=LeaveRequestRead)
async def reject_leave_request(
    request_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    manager: User = Depends(manager_or_admin),
) -> LeaveRequestRead:
    return await leave_service.reject(
        db, org_id=org_id, request_id=request_id, decided_by=manager.id
    )

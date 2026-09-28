import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_employee, get_current_org_id, require_role
from app.models.employee import Employee
from app.models.overtime_request import OvertimeRequestStatus
from app.models.user import User, UserRole
from app.schemas.overtime import OvertimeRequestCreate, OvertimeRequestRead
from app.services import overtime_service

router = APIRouter()

manager_or_admin = require_role(UserRole.ADMIN, UserRole.MANAGER)


@router.post("", response_model=OvertimeRequestRead, status_code=201)
async def create_overtime_request(
    data: OvertimeRequestCreate,
    org_id: uuid.UUID = Depends(get_current_org_id),
    employee: Employee = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
) -> OvertimeRequestRead:
    return await overtime_service.create_request(
        db, org_id=org_id, employee_id=employee.id, data=data
    )


@router.get("/me", response_model=list[OvertimeRequestRead])
async def list_my_overtime_requests(
    org_id: uuid.UUID = Depends(get_current_org_id),
    employee: Employee = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
) -> list[OvertimeRequestRead]:
    return await overtime_service.list_requests(db, org_id=org_id, employee_id=employee.id)


@router.get("", response_model=list[OvertimeRequestRead])
async def list_overtime_requests(
    status_filter: OvertimeRequestStatus | None = Query(default=None, alias="status"),
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _manager: User = Depends(manager_or_admin),
) -> list[OvertimeRequestRead]:
    return await overtime_service.list_requests(db, org_id=org_id, status_filter=status_filter)


@router.patch("/{request_id}/approve", response_model=OvertimeRequestRead)
async def approve_overtime_request(
    request_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    manager: User = Depends(manager_or_admin),
) -> OvertimeRequestRead:
    return await overtime_service.approve(
        db, org_id=org_id, request_id=request_id, decided_by=manager.id
    )


@router.patch("/{request_id}/reject", response_model=OvertimeRequestRead)
async def reject_overtime_request(
    request_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    manager: User = Depends(manager_or_admin),
) -> OvertimeRequestRead:
    return await overtime_service.reject(
        db, org_id=org_id, request_id=request_id, decided_by=manager.id
    )

import uuid
from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_employee, get_current_org_id, require_role
from app.models.employee import Employee
from app.models.user import User, UserRole
from app.schemas.attendance import TimeEntryRead, TimesheetResponse
from app.services import attendance_service

router = APIRouter()

manager_or_admin = require_role(UserRole.ADMIN, UserRole.MANAGER)


def _default_week_start() -> date:
    today = datetime.now(UTC).date()
    return today - timedelta(days=today.weekday())


@router.post("/clock-in", response_model=TimeEntryRead, status_code=201)
async def clock_in(
    org_id: uuid.UUID = Depends(get_current_org_id),
    employee: Employee = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
) -> TimeEntryRead:
    return await attendance_service.clock_in(db, org_id=org_id, employee_id=employee.id)


@router.post("/clock-out", response_model=TimeEntryRead)
async def clock_out(
    org_id: uuid.UUID = Depends(get_current_org_id),
    employee: Employee = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
) -> TimeEntryRead:
    return await attendance_service.clock_out(db, org_id=org_id, employee_id=employee.id)


@router.get("/me", response_model=list[TimeEntryRead])
async def list_my_entries(
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    org_id: uuid.UUID = Depends(get_current_org_id),
    employee: Employee = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
) -> list[TimeEntryRead]:
    return await attendance_service.list_entries(
        db, org_id=org_id, employee_id=employee.id, start=start, end=end
    )


@router.get("/me/timesheet", response_model=TimesheetResponse)
async def my_timesheet(
    week_start: date | None = Query(default=None),
    org_id: uuid.UUID = Depends(get_current_org_id),
    employee: Employee = Depends(get_current_employee),
    db: AsyncSession = Depends(get_db),
) -> TimesheetResponse:
    return await attendance_service.compute_timesheet(
        db,
        org_id=org_id,
        employee_id=employee.id,
        week_start=week_start or _default_week_start(),
    )


@router.get("/active", response_model=list[TimeEntryRead])
async def list_active_entries(
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _manager: User = Depends(manager_or_admin),
) -> list[TimeEntryRead]:
    return await attendance_service.list_active_entries(db, org_id=org_id)


@router.get("/employees/{employee_id}", response_model=list[TimeEntryRead])
async def list_employee_entries(
    employee_id: uuid.UUID,
    start: date | None = Query(default=None),
    end: date | None = Query(default=None),
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _manager: User = Depends(manager_or_admin),
) -> list[TimeEntryRead]:
    return await attendance_service.list_entries(
        db, org_id=org_id, employee_id=employee_id, start=start, end=end
    )


@router.get("/employees/{employee_id}/timesheet", response_model=TimesheetResponse)
async def employee_timesheet(
    employee_id: uuid.UUID,
    week_start: date | None = Query(default=None),
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _manager: User = Depends(manager_or_admin),
) -> TimesheetResponse:
    return await attendance_service.compute_timesheet(
        db,
        org_id=org_id,
        employee_id=employee_id,
        week_start=week_start or _default_week_start(),
    )

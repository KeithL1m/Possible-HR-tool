import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.employee import Employee
from app.models.leave_request import LeaveRequest, LeaveRequestStatus
from app.models.leave_type_config import LeaveTypeConfig
from app.models.leave_type_override import LeaveTypeOverride
from app.schemas.leave import LeaveBalanceRead, LeaveRequestCreate
from app.services import audit_service, leave_type_service, notification_service


def _day_count(start_date, end_date) -> int:
    return (end_date - start_date).days + 1


async def _get_leave_type_or_404(
    db: AsyncSession, *, org_id: uuid.UUID, leave_type_id: uuid.UUID
) -> LeaveTypeConfig:
    result = await db.execute(
        select(LeaveTypeConfig).where(
            LeaveTypeConfig.id == leave_type_id, LeaveTypeConfig.org_id == org_id
        )
    )
    leave_type = result.scalar_one_or_none()
    if leave_type is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave type not found")
    return leave_type


async def get_balance(
    db: AsyncSession, *, org_id: uuid.UUID, employee_id: uuid.UUID, leave_type_id: uuid.UUID
) -> LeaveBalanceRead:
    """A per-employee override, if one exists, wins over the org's default
    for this leave type — see LeaveTypeOverride. "Used" is computed on the
    fly from approved requests rather than a stored counter, so it can
    never drift out of sync. A request's year is based on its start_date —
    one spanning New Year's is attributed entirely to the year it starts in
    (a deliberate simplification, not a bug)."""
    leave_type = await _get_leave_type_or_404(db, org_id=org_id, leave_type_id=leave_type_id)

    override = (
        await db.execute(
            select(LeaveTypeOverride).where(
                LeaveTypeOverride.org_id == org_id,
                LeaveTypeOverride.employee_id == employee_id,
                LeaveTypeOverride.leave_type_id == leave_type_id,
            )
        )
    ).scalar_one_or_none()
    allocated = override.days_per_year if override is not None else leave_type.default_days_per_year

    if allocated is None:
        return LeaveBalanceRead(
            leave_type_id=leave_type_id,
            leave_type_name=leave_type.name,
            allocated=None,
            used=0,
            available=None,
        )

    approved = (
        await db.execute(
            select(LeaveRequest).where(
                LeaveRequest.org_id == org_id,
                LeaveRequest.employee_id == employee_id,
                LeaveRequest.leave_type_id == leave_type_id,
                LeaveRequest.status == LeaveRequestStatus.APPROVED,
            )
        )
    ).scalars().all()

    current_year = datetime.now(UTC).year
    used = sum(_day_count(r.start_date, r.end_date) for r in approved if r.start_date.year == current_year)

    return LeaveBalanceRead(
        leave_type_id=leave_type_id,
        leave_type_name=leave_type.name,
        allocated=allocated,
        used=used,
        available=allocated - used,
    )


async def get_all_balances(
    db: AsyncSession, *, org_id: uuid.UUID, employee_id: uuid.UUID
) -> list[LeaveBalanceRead]:
    leave_types = await leave_type_service.list_leave_types(db, org_id=org_id)
    return [
        await get_balance(db, org_id=org_id, employee_id=employee_id, leave_type_id=lt.id)
        for lt in leave_types
    ]


async def _has_overlap(
    db: AsyncSession, *, org_id: uuid.UUID, employee_id: uuid.UUID, data: LeaveRequestCreate
) -> bool:
    result = await db.execute(
        select(LeaveRequest).where(
            LeaveRequest.org_id == org_id,
            LeaveRequest.employee_id == employee_id,
            LeaveRequest.status.in_([LeaveRequestStatus.PENDING, LeaveRequestStatus.APPROVED]),
            LeaveRequest.start_date <= data.end_date,
            LeaveRequest.end_date >= data.start_date,
        )
    )
    return result.scalar_one_or_none() is not None


async def create_request(
    db: AsyncSession, *, org_id: uuid.UUID, employee_id: uuid.UUID, data: LeaveRequestCreate
) -> LeaveRequest:
    if await _has_overlap(db, org_id=org_id, employee_id=employee_id, data=data):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This overlaps an existing pending or approved leave request",
        )

    balance = await get_balance(
        db, org_id=org_id, employee_id=employee_id, leave_type_id=data.leave_type_id
    )
    requested_days = _day_count(data.start_date, data.end_date)
    if balance.available is not None and requested_days > balance.available:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"This request needs {requested_days} day(s) but only "
                f"{balance.available} {balance.leave_type_name} day(s) remain this year"
            ),
        )

    request = LeaveRequest(org_id=org_id, employee_id=employee_id, **data.model_dump())
    db.add(request)
    await db.flush()  # populate request.id before notifying below

    employee = (
        await db.execute(
            select(Employee).where(Employee.id == employee_id, Employee.org_id == org_id)
        )
    ).scalar_one()
    await notification_service.notify_managers_of_submission(
        db,
        org_id=org_id,
        submitter_user_id=employee.user_id,
        message=(
            f"{employee.first_name} {employee.last_name} requested {balance.leave_type_name} "
            f"leave ({data.start_date} – {data.end_date})"
        ),
        entity_type="leave_request",
        entity_id=request.id,
        email_subject="New leave request to review",
    )

    await db.commit()
    await db.refresh(request)
    return request


async def list_requests(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    employee_id: uuid.UUID | None = None,
    status_filter: LeaveRequestStatus | None = None,
) -> list[LeaveRequest]:
    query = select(LeaveRequest).where(LeaveRequest.org_id == org_id)
    if employee_id is not None:
        query = query.where(LeaveRequest.employee_id == employee_id)
    if status_filter is not None:
        query = query.where(LeaveRequest.status == status_filter)
    query = query.order_by(LeaveRequest.start_date.desc())
    result = await db.execute(query)
    return list(result.scalars().all())


async def _get_pending_or_404(
    db: AsyncSession, *, org_id: uuid.UUID, request_id: uuid.UUID
) -> LeaveRequest:
    result = await db.execute(
        select(LeaveRequest).where(LeaveRequest.id == request_id, LeaveRequest.org_id == org_id)
    )
    request = result.scalar_one_or_none()
    if request is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found")
    if request.status != LeaveRequestStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Request has already been decided"
        )
    return request


async def approve(
    db: AsyncSession, *, org_id: uuid.UUID, request_id: uuid.UUID, decided_by: uuid.UUID
) -> LeaveRequest:
    request = await _get_pending_or_404(db, org_id=org_id, request_id=request_id)
    request.status = LeaveRequestStatus.APPROVED
    request.decided_by = decided_by
    request.decided_at = datetime.now(UTC)

    leave_type = await _get_leave_type_or_404(
        db, org_id=org_id, leave_type_id=request.leave_type_id
    )
    await audit_service.record(
        db,
        org_id=org_id,
        actor_user_id=decided_by,
        action="leave_request.approved",
        entity_type="leave_request",
        entity_id=request.id,
    )
    await notification_service.notify_employee_of_decision(
        db,
        org_id=org_id,
        employee_id=request.employee_id,
        message=(
            f"Your {leave_type.name} leave request "
            f"({request.start_date} – {request.end_date}) was approved"
        ),
        entity_type="leave_request",
        entity_id=request.id,
        email_subject="Your leave request was approved",
    )
    await db.commit()
    await db.refresh(request)
    return request


async def reject(
    db: AsyncSession, *, org_id: uuid.UUID, request_id: uuid.UUID, decided_by: uuid.UUID
) -> LeaveRequest:
    request = await _get_pending_or_404(db, org_id=org_id, request_id=request_id)
    request.status = LeaveRequestStatus.REJECTED
    request.decided_by = decided_by
    request.decided_at = datetime.now(UTC)

    leave_type = await _get_leave_type_or_404(
        db, org_id=org_id, leave_type_id=request.leave_type_id
    )
    await audit_service.record(
        db,
        org_id=org_id,
        actor_user_id=decided_by,
        action="leave_request.rejected",
        entity_type="leave_request",
        entity_id=request.id,
    )
    await notification_service.notify_employee_of_decision(
        db,
        org_id=org_id,
        employee_id=request.employee_id,
        message=(
            f"Your {leave_type.name} leave request "
            f"({request.start_date} – {request.end_date}) was rejected"
        ),
        entity_type="leave_request",
        entity_id=request.id,
        email_subject="Your leave request was rejected",
    )
    await db.commit()
    await db.refresh(request)
    return request

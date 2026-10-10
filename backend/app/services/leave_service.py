import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.employee import Employee
from app.models.leave_request import LeaveRequest, LeaveRequestStatus
from app.schemas.leave import LeaveRequestCreate
from app.services import audit_service, notification_service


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
            f"{employee.first_name} {employee.last_name} requested {data.leave_type.value} "
            f"leave ({data.start_date} – {data.end_date})"
        ),
        entity_type="leave_request",
        entity_id=request.id,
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
            f"Your {request.leave_type.value} leave request "
            f"({request.start_date} – {request.end_date}) was approved"
        ),
        entity_type="leave_request",
        entity_id=request.id,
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
            f"Your {request.leave_type.value} leave request "
            f"({request.start_date} – {request.end_date}) was rejected"
        ),
        entity_type="leave_request",
        entity_id=request.id,
    )
    await db.commit()
    await db.refresh(request)
    return request

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.employee import Employee
from app.models.overtime_request import OvertimeRequest, OvertimeRequestStatus
from app.schemas.overtime import OvertimeRequestCreate
from app.services import audit_service, notification_service


async def create_request(
    db: AsyncSession, *, org_id: uuid.UUID, employee_id: uuid.UUID, data: OvertimeRequestCreate
) -> OvertimeRequest:
    request = OvertimeRequest(org_id=org_id, employee_id=employee_id, **data.model_dump())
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
            f"{employee.first_name} {employee.last_name} requested overtime on "
            f"{data.date} ({data.expected_hours}h)"
        ),
        entity_type="overtime_request",
        entity_id=request.id,
        email_subject="New overtime request to review",
    )

    await db.commit()
    await db.refresh(request)
    return request


async def list_requests(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    employee_id: uuid.UUID | None = None,
    status_filter: OvertimeRequestStatus | None = None,
) -> list[OvertimeRequest]:
    query = select(OvertimeRequest).where(OvertimeRequest.org_id == org_id)
    if employee_id is not None:
        query = query.where(OvertimeRequest.employee_id == employee_id)
    if status_filter is not None:
        query = query.where(OvertimeRequest.status == status_filter)
    query = query.order_by(OvertimeRequest.date.desc())
    result = await db.execute(query)
    return list(result.scalars().all())


async def _get_pending_or_404(
    db: AsyncSession, *, org_id: uuid.UUID, request_id: uuid.UUID
) -> OvertimeRequest:
    result = await db.execute(
        select(OvertimeRequest).where(
            OvertimeRequest.id == request_id, OvertimeRequest.org_id == org_id
        )
    )
    request = result.scalar_one_or_none()
    if request is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found")
    if request.status != OvertimeRequestStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Request has already been decided"
        )
    return request


async def approve(
    db: AsyncSession, *, org_id: uuid.UUID, request_id: uuid.UUID, decided_by: uuid.UUID
) -> OvertimeRequest:
    request = await _get_pending_or_404(db, org_id=org_id, request_id=request_id)
    request.status = OvertimeRequestStatus.APPROVED
    request.decided_by = decided_by
    request.decided_at = datetime.now(UTC)

    await audit_service.record(
        db,
        org_id=org_id,
        actor_user_id=decided_by,
        action="overtime_request.approved",
        entity_type="overtime_request",
        entity_id=request.id,
    )
    await notification_service.notify_employee_of_decision(
        db,
        org_id=org_id,
        employee_id=request.employee_id,
        message=f"Your overtime request for {request.date} was approved",
        entity_type="overtime_request",
        entity_id=request.id,
        email_subject="Your overtime request was approved",
    )
    await db.commit()
    await db.refresh(request)
    return request


async def reject(
    db: AsyncSession, *, org_id: uuid.UUID, request_id: uuid.UUID, decided_by: uuid.UUID
) -> OvertimeRequest:
    request = await _get_pending_or_404(db, org_id=org_id, request_id=request_id)
    request.status = OvertimeRequestStatus.REJECTED
    request.decided_by = decided_by
    request.decided_at = datetime.now(UTC)

    await audit_service.record(
        db,
        org_id=org_id,
        actor_user_id=decided_by,
        action="overtime_request.rejected",
        entity_type="overtime_request",
        entity_id=request.id,
    )
    await notification_service.notify_employee_of_decision(
        db,
        org_id=org_id,
        employee_id=request.employee_id,
        message=f"Your overtime request for {request.date} was rejected",
        entity_type="overtime_request",
        entity_id=request.id,
        email_subject="Your overtime request was rejected",
    )
    await db.commit()
    await db.refresh(request)
    return request

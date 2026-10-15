import uuid

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.leave_request import LeaveRequest
from app.models.leave_type_config import LeaveTypeConfig
from app.models.leave_type_override import LeaveTypeOverride
from app.schemas.leave_type import LeaveTypeCreate, LeaveTypeOverrideSet, LeaveTypeUpdate


async def list_leave_types(db: AsyncSession, *, org_id: uuid.UUID) -> list[LeaveTypeConfig]:
    result = await db.execute(
        select(LeaveTypeConfig).where(LeaveTypeConfig.org_id == org_id).order_by(LeaveTypeConfig.name)
    )
    return list(result.scalars().all())


async def create_leave_type(
    db: AsyncSession, *, org_id: uuid.UUID, data: LeaveTypeCreate
) -> LeaveTypeConfig:
    leave_type = LeaveTypeConfig(org_id=org_id, **data.model_dump())
    db.add(leave_type)
    await db.commit()
    await db.refresh(leave_type)
    return leave_type


async def _get_or_404(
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


async def update_leave_type(
    db: AsyncSession, *, org_id: uuid.UUID, leave_type_id: uuid.UUID, data: LeaveTypeUpdate
) -> LeaveTypeConfig:
    leave_type = await _get_or_404(db, org_id=org_id, leave_type_id=leave_type_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(leave_type, field, value)
    await db.commit()
    await db.refresh(leave_type)
    return leave_type


async def delete_leave_type(
    db: AsyncSession, *, org_id: uuid.UUID, leave_type_id: uuid.UUID
) -> None:
    leave_type = await _get_or_404(db, org_id=org_id, leave_type_id=leave_type_id)

    in_use = await db.execute(
        select(LeaveRequest).where(LeaveRequest.leave_type_id == leave_type_id)
    )
    if in_use.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This leave type is used by existing leave requests and can't be deleted",
        )

    await db.execute(
        delete(LeaveTypeOverride).where(LeaveTypeOverride.leave_type_id == leave_type_id)
    )
    await db.delete(leave_type)
    await db.commit()


async def list_employee_overrides(
    db: AsyncSession, *, org_id: uuid.UUID, employee_id: uuid.UUID
) -> list[dict]:
    """One entry per org leave type, with the employee's override (if any)
    merged in — so the frontend always sees the full set of types, not just
    the ones an override happens to exist for."""
    leave_types = await list_leave_types(db, org_id=org_id)
    overrides = {
        o.leave_type_id: o
        for o in (
            await db.execute(
                select(LeaveTypeOverride).where(
                    LeaveTypeOverride.org_id == org_id,
                    LeaveTypeOverride.employee_id == employee_id,
                )
            )
        )
        .scalars()
        .all()
    }
    return [
        {
            "leave_type_id": lt.id,
            "leave_type_name": lt.name,
            "days_per_year": overrides[lt.id].days_per_year if lt.id in overrides else lt.default_days_per_year,
            "is_override": lt.id in overrides,
        }
        for lt in leave_types
    ]


async def set_employee_override(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    employee_id: uuid.UUID,
    leave_type_id: uuid.UUID,
    data: LeaveTypeOverrideSet,
) -> None:
    await _get_or_404(db, org_id=org_id, leave_type_id=leave_type_id)  # 404 if the type doesn't exist

    result = await db.execute(
        select(LeaveTypeOverride).where(
            LeaveTypeOverride.org_id == org_id,
            LeaveTypeOverride.employee_id == employee_id,
            LeaveTypeOverride.leave_type_id == leave_type_id,
        )
    )
    override = result.scalar_one_or_none()
    if override is None:
        db.add(
            LeaveTypeOverride(
                org_id=org_id,
                employee_id=employee_id,
                leave_type_id=leave_type_id,
                days_per_year=data.days_per_year,
            )
        )
    else:
        override.days_per_year = data.days_per_year
    await db.commit()


async def clear_employee_override(
    db: AsyncSession, *, org_id: uuid.UUID, employee_id: uuid.UUID, leave_type_id: uuid.UUID
) -> None:
    await db.execute(
        delete(LeaveTypeOverride).where(
            LeaveTypeOverride.org_id == org_id,
            LeaveTypeOverride.employee_id == employee_id,
            LeaveTypeOverride.leave_type_id == leave_type_id,
        )
    )
    await db.commit()

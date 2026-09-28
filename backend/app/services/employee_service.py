import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.employee import Employee
from app.schemas.employee import EmployeeCreate, EmployeeUpdate
from app.services import audit_service


async def _get_or_404(db: AsyncSession, *, org_id: uuid.UUID, employee_id: uuid.UUID) -> Employee:
    result = await db.execute(
        select(Employee).where(Employee.id == employee_id, Employee.org_id == org_id)
    )
    employee = result.scalar_one_or_none()
    if employee is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
    return employee


async def list_employees(db: AsyncSession, *, org_id: uuid.UUID) -> list[Employee]:
    result = await db.execute(select(Employee).where(Employee.org_id == org_id))
    return list(result.scalars().all())


async def get_employee(db: AsyncSession, *, org_id: uuid.UUID, employee_id: uuid.UUID) -> Employee:
    return await _get_or_404(db, org_id=org_id, employee_id=employee_id)


async def create_employee(
    db: AsyncSession, *, org_id: uuid.UUID, actor_user_id: uuid.UUID, data: EmployeeCreate
) -> Employee:
    employee = Employee(org_id=org_id, **data.model_dump())
    db.add(employee)
    await db.flush()

    await audit_service.record(
        db,
        org_id=org_id,
        actor_user_id=actor_user_id,
        action="employee.created",
        entity_type="employee",
        entity_id=employee.id,
        after=data.model_dump(mode="json"),
    )
    await db.commit()
    await db.refresh(employee)
    return employee


async def update_employee(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    employee_id: uuid.UUID,
    data: EmployeeUpdate,
) -> Employee:
    employee = await _get_or_404(db, org_id=org_id, employee_id=employee_id)
    before = {
        "first_name": employee.first_name,
        "last_name": employee.last_name,
        "job_title": employee.job_title,
        "department_id": str(employee.department_id) if employee.department_id else None,
        "status": employee.status.value,
    }

    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(employee, field, value)

    await audit_service.record(
        db,
        org_id=org_id,
        actor_user_id=actor_user_id,
        action="employee.updated",
        entity_type="employee",
        entity_id=employee.id,
        before=before,
        after=data.model_dump(mode="json", exclude_unset=True),
    )
    await db.commit()
    await db.refresh(employee)
    return employee

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_org_id, get_current_user, require_role
from app.models.department import Department
from app.models.user import User, UserRole
from app.schemas.department import DepartmentCreate, DepartmentRead, DepartmentUpdate

router = APIRouter()

admin_only = require_role(UserRole.ADMIN)


async def _get_or_404(
    db: AsyncSession, *, org_id: uuid.UUID, department_id: uuid.UUID
) -> Department:
    result = await db.execute(
        select(Department).where(Department.id == department_id, Department.org_id == org_id)
    )
    department = result.scalar_one_or_none()
    if department is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found")
    return department


@router.get("", response_model=list[DepartmentRead])
async def list_departments(
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> list[DepartmentRead]:
    result = await db.execute(select(Department).where(Department.org_id == org_id))
    return list(result.scalars().all())


@router.post("", response_model=DepartmentRead, status_code=201)
async def create_department(
    data: DepartmentCreate,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(admin_only),
) -> DepartmentRead:
    department = Department(org_id=org_id, **data.model_dump())
    db.add(department)
    await db.commit()
    await db.refresh(department)
    return department


@router.patch("/{department_id}", response_model=DepartmentRead)
async def update_department(
    department_id: uuid.UUID,
    data: DepartmentUpdate,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(admin_only),
) -> DepartmentRead:
    department = await _get_or_404(db, org_id=org_id, department_id=department_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(department, field, value)
    await db.commit()
    await db.refresh(department)
    return department


@router.delete("/{department_id}", status_code=204)
async def delete_department(
    department_id: uuid.UUID,
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(admin_only),
) -> None:
    department = await _get_or_404(db, org_id=org_id, department_id=department_id)
    await db.delete(department)
    await db.commit()

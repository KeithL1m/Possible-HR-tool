from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_org_id, require_role
from app.models.organization import Organization
from app.models.user import UserRole
from app.schemas.organization import OrganizationRead, OrganizationUpdate

router = APIRouter()


async def _get_org(db: AsyncSession, org_id) -> Organization:
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    return result.scalar_one()


@router.get("/me", response_model=OrganizationRead)
async def get_my_organization(
    org_id=Depends(get_current_org_id), db: AsyncSession = Depends(get_db)
) -> Organization:
    return await _get_org(db, org_id)


@router.patch("/me", response_model=OrganizationRead)
async def update_my_organization(
    data: OrganizationUpdate,
    org_id=Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _admin=Depends(require_role(UserRole.ADMIN)),
) -> Organization:
    org = await _get_org(db, org_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(org, field, value)
    await db.commit()
    await db.refresh(org)
    return org

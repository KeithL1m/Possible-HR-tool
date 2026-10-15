import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_org_id, require_role
from app.models.user import User, UserRole
from app.schemas.sent_email import SentEmailRead
from app.services import email_service

router = APIRouter()

admin_only = require_role(UserRole.ADMIN)


@router.get("", response_model=list[SentEmailRead])
async def list_mailbox(
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(admin_only),
) -> list[SentEmailRead]:
    return await email_service.list_sent_emails(db, org_id=org_id)

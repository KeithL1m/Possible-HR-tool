import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_org_id, require_role
from app.models.user import User, UserRole
from app.schemas.audit_log import AuditLogRead
from app.services import audit_service

router = APIRouter()

manager_or_admin = require_role(UserRole.ADMIN, UserRole.MANAGER)


@router.get("", response_model=list[AuditLogRead])
async def list_audit_logs(
    limit: int = Query(default=20, le=100),
    entity_type: str | None = Query(default=None),
    entity_id: uuid.UUID | None = Query(default=None),
    org_id: uuid.UUID = Depends(get_current_org_id),
    db: AsyncSession = Depends(get_db),
    _manager: User = Depends(manager_or_admin),
) -> list[AuditLogRead]:
    rows = await audit_service.list_recent(
        db, org_id=org_id, limit=limit, entity_type=entity_type, entity_id=entity_id
    )
    return [
        AuditLogRead(
            id=log.id,
            action=log.action,
            entity_type=log.entity_type,
            entity_id=log.entity_id,
            actor_user_id=log.actor_user_id,
            actor_email=actor_email,
            created_at=log.created_at,
        )
        for log, actor_email in rows
    ]

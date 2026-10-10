import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.notification import NotificationRead, UnreadCountResponse
from app.services import notification_service

router = APIRouter()


@router.get("", response_model=list[NotificationRead])
async def list_my_notifications(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[NotificationRead]:
    return await notification_service.list_my_notifications(
        db, org_id=current_user.org_id, user_id=current_user.id
    )


@router.get("/unread-count", response_model=UnreadCountResponse)
async def unread_count(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UnreadCountResponse:
    count = await notification_service.count_unread(
        db, org_id=current_user.org_id, user_id=current_user.id
    )
    return UnreadCountResponse(count=count)


@router.post("/{notification_id}/read", response_model=NotificationRead)
async def mark_read(
    notification_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> NotificationRead:
    return await notification_service.mark_read(
        db, org_id=current_user.org_id, user_id=current_user.id, notification_id=notification_id
    )


@router.post("/read-all", status_code=204)
async def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await notification_service.mark_all_read(
        db, org_id=current_user.org_id, user_id=current_user.id
    )

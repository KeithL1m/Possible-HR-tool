import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.employee import Employee
from app.models.notification import Notification
from app.models.user import User, UserRole
from app.services import email_service


async def notify_managers_of_submission(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    submitter_user_id: uuid.UUID | None,
    message: str,
    entity_type: str,
    entity_id: uuid.UUID,
    email_subject: str,
) -> None:
    """One notification per active admin/manager in the org, excluding the
    submitter themselves (a manager filing their own request shouldn't get a
    "heads up, you did a thing" notification about it). Each also gets the
    email counterpart — same message, same recipients."""
    result = await db.execute(
        select(User).where(
            User.org_id == org_id,
            User.role.in_([UserRole.ADMIN, UserRole.MANAGER]),
            User.is_active.is_(True),
        )
    )
    for recipient in result.scalars().all():
        if recipient.id == submitter_user_id:
            continue
        db.add(
            Notification(
                org_id=org_id,
                recipient_user_id=recipient.id,
                message=message,
                entity_type=entity_type,
                entity_id=entity_id,
            )
        )
        email_service.send_notification_email(
            to_email=recipient.email,
            subject=email_subject,
            message=message,
            entity_type=entity_type,
        )


async def notify_employee_of_decision(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    employee_id: uuid.UUID,
    message: str,
    entity_type: str,
    entity_id: uuid.UUID,
    email_subject: str,
) -> None:
    """No-op if the employee has no linked login — same as how the rest of
    the app treats "not linked" (nothing to notify)."""
    result = await db.execute(
        select(Employee).where(Employee.id == employee_id, Employee.org_id == org_id)
    )
    employee = result.scalar_one_or_none()
    if employee is None or employee.user_id is None:
        return

    db.add(
        Notification(
            org_id=org_id,
            recipient_user_id=employee.user_id,
            message=message,
            entity_type=entity_type,
            entity_id=entity_id,
        )
    )

    user_result = await db.execute(select(User).where(User.id == employee.user_id))
    user = user_result.scalar_one_or_none()
    if user is not None:
        email_service.send_notification_email(
            to_email=user.email,
            subject=email_subject,
            message=message,
            entity_type=entity_type,
        )


async def list_my_notifications(
    db: AsyncSession, *, org_id: uuid.UUID, user_id: uuid.UUID, limit: int = 20
) -> list[Notification]:
    result = await db.execute(
        select(Notification)
        .where(Notification.org_id == org_id, Notification.recipient_user_id == user_id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
    )
    return list(result.scalars().all())


async def count_unread(db: AsyncSession, *, org_id: uuid.UUID, user_id: uuid.UUID) -> int:
    result = await db.execute(
        select(func.count()).select_from(Notification).where(
            Notification.org_id == org_id,
            Notification.recipient_user_id == user_id,
            Notification.read_at.is_(None),
        )
    )
    return result.scalar_one()


async def mark_read(
    db: AsyncSession, *, org_id: uuid.UUID, user_id: uuid.UUID, notification_id: uuid.UUID
) -> Notification:
    result = await db.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.org_id == org_id,
            Notification.recipient_user_id == user_id,
        )
    )
    notification = result.scalar_one_or_none()
    if notification is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")

    if notification.read_at is None:
        notification.read_at = datetime.now(UTC)
        await db.commit()
        await db.refresh(notification)
    return notification


async def mark_all_read(db: AsyncSession, *, org_id: uuid.UUID, user_id: uuid.UUID) -> None:
    await db.execute(
        update(Notification)
        .where(
            Notification.org_id == org_id,
            Notification.recipient_user_id == user_id,
            Notification.read_at.is_(None),
        )
        .values(read_at=datetime.now(UTC))
    )
    await db.commit()

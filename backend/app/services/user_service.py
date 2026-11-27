import secrets
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, hash_token
from app.models.employee import Employee
from app.models.mfa_recovery_code import MfaRecoveryCode
from app.models.trusted_device import TrustedDevice
from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate
from app.services import audit_service, email_service


async def list_users(db: AsyncSession, *, org_id: uuid.UUID) -> list[User]:
    result = await db.execute(select(User).where(User.org_id == org_id))
    return list(result.scalars().all())


async def _get_or_404(db: AsyncSession, *, org_id: uuid.UUID, user_id: uuid.UUID) -> User:
    result = await db.execute(select(User).where(User.id == user_id, User.org_id == org_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


async def create_user(
    db: AsyncSession, *, org_id: uuid.UUID, actor_user_id: uuid.UUID, data: UserCreate
) -> tuple[User, str]:
    existing = await db.execute(select(User).where(User.org_id == org_id, User.email == data.email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already in use")

    employee: Employee | None = None
    if data.employee_id is not None:
        result = await db.execute(
            select(Employee).where(Employee.id == data.employee_id, Employee.org_id == org_id)
        )
        employee = result.scalar_one_or_none()
        if employee is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
        if employee.user_id is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This employee already has a linked login account",
            )

    temporary_password = secrets.token_urlsafe(12)
    verification_token = secrets.token_urlsafe(32)
    user = User(
        org_id=org_id,
        email=data.email,
        hashed_password=hash_password(temporary_password),
        role=data.role,
        must_change_password=True,
        email_verification_token_hash=hash_token(verification_token),
        email_verification_expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    db.add(user)
    await db.flush()  # populate user.id before linking the employee below

    if employee is not None:
        employee.user_id = user.id

    await audit_service.record(
        db,
        org_id=org_id,
        actor_user_id=actor_user_id,
        action="user.created",
        entity_type="user",
        entity_id=user.id,
        after={
            "email": data.email,
            "role": data.role.value,
            "employee_id": str(data.employee_id) if data.employee_id else None,
        },
    )
    await db.commit()
    await db.refresh(user)

    await email_service.send_temporary_password_email(
        db, org_id=org_id, to_email=data.email, temporary_password=temporary_password
    )
    await email_service.send_verification_email(
        db, org_id=org_id, to_email=data.email, verification_token=verification_token
    )

    return user, temporary_password


async def update_user(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    user_id: uuid.UUID,
    data: UserUpdate,
) -> User:
    user = await _get_or_404(db, org_id=org_id, user_id=user_id)
    updates = data.model_dump(exclude_unset=True)

    for field, value in updates.items():
        setattr(user, field, value)

    if "is_active" in updates:
        await audit_service.record(
            db,
            org_id=org_id,
            actor_user_id=actor_user_id,
            action="user.activated" if updates["is_active"] else "user.deactivated",
            entity_type="user",
            entity_id=user.id,
        )

    await db.commit()
    await db.refresh(user)
    return user


async def admin_disable_mfa(
    db: AsyncSession, *, org_id: uuid.UUID, actor_user_id: uuid.UUID, user_id: uuid.UUID
) -> User:
    """For the lost-device-and-lost-recovery-codes dead end — an admin can
    force-disable MFA on someone else's account without needing their
    password, unlike the self-service disable in auth_service."""
    user = await _get_or_404(db, org_id=org_id, user_id=user_id)

    user.mfa_enabled = False
    user.mfa_secret = None
    await db.execute(delete(MfaRecoveryCode).where(MfaRecoveryCode.user_id == user.id))
    await db.execute(delete(TrustedDevice).where(TrustedDevice.user_id == user.id))

    await audit_service.record(
        db,
        org_id=org_id,
        actor_user_id=actor_user_id,
        action="user.mfa_disabled_by_admin",
        entity_type="user",
        entity_id=user.id,
    )

    await db.commit()
    await db.refresh(user)
    return user

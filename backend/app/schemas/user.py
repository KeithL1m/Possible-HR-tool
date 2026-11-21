import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr

from app.models.user import UserRole


class UserCreate(BaseModel):
    email: EmailStr
    role: UserRole
    # If set, links the new login to an existing Employee record (the usual
    # "give this already-added employee a login" flow). Omit to create a
    # standalone account with no Employee attached yet.
    employee_id: uuid.UUID | None = None


class UserUpdate(BaseModel):
    is_active: bool | None = None


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    role: UserRole
    is_active: bool
    must_change_password: bool
    email_verified: bool
    mfa_enabled: bool
    created_at: datetime


class UserCreateResponse(BaseModel):
    user: UserRead
    # Still returned directly for now, alongside the simulated email, since
    # the "email" only logs to the server console rather than actually
    # reaching anyone. Once a real provider is wired up, stop returning this
    # and rely on email delivery as the one place the secret travels.
    temporary_password: str

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LeaveTypeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    default_days_per_year: int | None
    created_at: datetime


class LeaveTypeCreate(BaseModel):
    name: str
    # None = unlimited, same meaning as "unpaid" had before leave types were configurable.
    default_days_per_year: int | None = Field(default=None, ge=0, le=365)


class LeaveTypeUpdate(BaseModel):
    name: str | None = None
    default_days_per_year: int | None = Field(default=None, ge=0, le=365)


class LeaveTypeOverrideRead(BaseModel):
    leave_type_id: uuid.UUID
    leave_type_name: str
    days_per_year: int | None
    is_override: bool


class LeaveTypeOverrideSet(BaseModel):
    # None = unlimited for this employee specifically.
    days_per_year: int | None = Field(default=None, ge=0, le=365)

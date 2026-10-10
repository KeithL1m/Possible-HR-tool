import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class OrganizationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    overtime_threshold_hours: int
    last_swept_at: datetime | None
    last_swept_flagged_count: int | None
    created_at: datetime


class OrganizationUpdate(BaseModel):
    name: str | None = None
    # Hours worked beyond this in a single week count as overtime on
    # employee timesheets (see attendance_service.compute_timesheet).
    overtime_threshold_hours: int | None = Field(default=None, ge=1, le=168)

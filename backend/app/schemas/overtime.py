import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.models.overtime_request import OvertimeRequestStatus


class OvertimeRequestCreate(BaseModel):
    date: date
    expected_hours: float
    reason: str


class OvertimeRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    employee_id: uuid.UUID
    date: date
    expected_hours: float
    reason: str
    status: OvertimeRequestStatus
    decided_by: uuid.UUID | None
    decided_at: datetime | None

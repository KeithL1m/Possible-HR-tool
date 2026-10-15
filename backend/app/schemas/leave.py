import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, model_validator

from app.models.leave_request import LeaveRequestStatus


class LeaveRequestCreate(BaseModel):
    leave_type_id: uuid.UUID
    start_date: date
    end_date: date
    reason: str

    @model_validator(mode="after")
    def check_date_range(self) -> "LeaveRequestCreate":
        if self.end_date < self.start_date:
            raise ValueError("end_date must not be before start_date")
        return self


class LeaveRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    employee_id: uuid.UUID
    leave_type_id: uuid.UUID
    start_date: date
    end_date: date
    reason: str
    status: LeaveRequestStatus
    decided_by: uuid.UUID | None
    decided_at: datetime | None


class LeaveBalanceRead(BaseModel):
    leave_type_id: uuid.UUID
    leave_type_name: str
    # None for an unlimited leave type — nothing to allocate or run out of.
    allocated: int | None
    used: int
    available: int | None

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class TimeEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    employee_id: uuid.UUID
    clock_in: datetime
    clock_out: datetime | None
    needs_review: bool


class TimesheetDay(BaseModel):
    date: date
    hours: float


class TimesheetResponse(BaseModel):
    week_start: date
    week_end: date
    days: list[TimesheetDay]
    regular_hours: float
    overtime_hours: float
    total_hours: float


class SweepResponse(BaseModel):
    flagged_count: int
    last_swept_at: datetime


class OvertimeReconciliationRow(BaseModel):
    employee_id: uuid.UUID
    employee_name: str
    requested_hours: float
    worked_hours: float
    difference: float
    is_mismatch: bool

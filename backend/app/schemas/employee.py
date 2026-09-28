import uuid
from datetime import date

from pydantic import BaseModel, ConfigDict

from app.models.employee import EmployeeStatus


class EmployeeCreate(BaseModel):
    first_name: str
    last_name: str
    job_title: str
    hire_date: date
    department_id: uuid.UUID | None = None
    user_id: uuid.UUID | None = None


class EmployeeUpdate(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    job_title: str | None = None
    department_id: uuid.UUID | None = None
    status: EmployeeStatus | None = None


class EmployeeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    first_name: str
    last_name: str
    job_title: str
    hire_date: date
    department_id: uuid.UUID | None
    status: EmployeeStatus

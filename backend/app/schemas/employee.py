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
    user_id: uuid.UUID | None
    status: EmployeeStatus


class EmployeePersonalInfoUpdate(BaseModel):
    personal_email: str | None = None
    phone_number: str | None = None
    address: str | None = None
    date_of_birth: date | None = None
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None


class EmployeePersonalInfoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    personal_email: str | None
    phone_number: str | None
    address: str | None
    date_of_birth: date | None
    emergency_contact_name: str | None
    emergency_contact_phone: str | None

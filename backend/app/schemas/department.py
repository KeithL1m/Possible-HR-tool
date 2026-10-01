import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DepartmentCreate(BaseModel):
    name: str
    manager_employee_id: uuid.UUID | None = None


class DepartmentUpdate(BaseModel):
    name: str | None = None
    manager_employee_id: uuid.UUID | None = None


class DepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    manager_employee_id: uuid.UUID | None
    created_at: datetime

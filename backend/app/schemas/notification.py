import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    message: str
    entity_type: str
    entity_id: uuid.UUID
    read_at: datetime | None
    created_at: datetime


class UnreadCountResponse(BaseModel):
    count: int

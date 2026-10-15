import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class SentEmailRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    to_email: str
    subject: str
    body: str
    created_at: datetime

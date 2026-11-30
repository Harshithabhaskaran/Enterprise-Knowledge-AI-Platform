
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DocumentResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    uploaded_by_id: uuid.UUID | None
    filename: str
    content_type: str
    file_size: int = Field(ge=0)
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):
    tenant_id: uuid.UUID

    email: str = Field(
        min_length=5,
        max_length=255,
    )

    full_name: str = Field(
        min_length=2,
        max_length=255,
    )

    role: str = Field(
        default="member",
        pattern=r"^(admin|member)$",
    )


class UserUpdate(BaseModel):
    email: str | None = Field(
        default=None,
        min_length=5,
        max_length=255,
    )

    full_name: str | None = Field(
        default=None,
        min_length=2,
        max_length=255,
    )

    role: str | None = Field(
        default=None,
        pattern=r"^(admin|member)$",
    )


class UserResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    email: str
    full_name: str
    role: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

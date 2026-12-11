import uuid
from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field

RoleLiteral = Literal["admin", "teacher", "student"]


class UserBase(BaseModel):
    email: str = Field(..., max_length=254)
    name: str = Field(..., min_length=2, max_length=120)
    role: RoleLiteral = "student"
    custom_id: Optional[str] = Field(None, max_length=64)


class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=72)


class UserResponse(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    is_active: bool = True
    created_at: Optional[datetime] = None

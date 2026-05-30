"""User schemas for request/response validation."""

from pydantic import BaseModel, EmailStr, model_validator
from typing import Any, Optional
from uuid import UUID
from datetime import datetime


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    phone: Optional[str] = None


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    safety_mode: Optional[str] = None
    avatar_url: Optional[str] = None
    notification_token: Optional[str] = None
    share_location: Optional[bool] = None
    sos_enabled: Optional[bool] = None


class UserLocationUpdate(BaseModel):
    lat: float
    lng: float


class UserResponse(BaseModel):
    id: UUID
    email: str
    full_name: str
    phone: Optional[str] = None
    role: str
    safety_mode: str
    avatar_url: Optional[str] = None
    sos_enabled: bool
    share_location: bool
    is_active: bool
    is_verified: bool
    created_at: datetime

    model_config = {"from_attributes": True}

    @model_validator(mode="before")
    @classmethod
    def coerce_sqlalchemy_enums(cls, data: Any) -> Any:
        if hasattr(data, "role") and hasattr(data.role, "value"):
            return {
                "id": data.id,
                "email": data.email,
                "full_name": data.full_name,
                "phone": data.phone,
                "role": data.role.value,
                "safety_mode": data.safety_mode.value
                if hasattr(data.safety_mode, "value")
                else data.safety_mode,
                "avatar_url": data.avatar_url,
                "sos_enabled": data.sos_enabled,
                "share_location": data.share_location,
                "is_active": data.is_active,
                "is_verified": data.is_verified,
                "created_at": data.created_at,
            }
        return data


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

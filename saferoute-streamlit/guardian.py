"""Guardian circle schemas."""

from pydantic import BaseModel
from typing import Optional, List
from uuid import UUID
from datetime import datetime


class GuardianCircleCreate(BaseModel):
    name: str
    description: Optional[str] = None


class GuardianMemberAdd(BaseModel):
    name: str
    phone: str
    email: Optional[str] = None
    role: str = "guardian"
    receive_alerts: bool = True
    receive_location: bool = True


class GuardianMemberResponse(BaseModel):
    id: UUID
    name: str
    phone: str
    email: Optional[str] = None
    role: str
    is_registered: bool
    receive_alerts: bool
    receive_location: bool
    joined_at: datetime

    model_config = {"from_attributes": True}


class GuardianCircleResponse(BaseModel):
    id: UUID
    name: str
    description: Optional[str] = None
    is_active: bool
    members: List[GuardianMemberResponse] = []
    created_at: datetime

    model_config = {"from_attributes": True}


class GuardianAlertResponse(BaseModel):
    id: UUID
    alert_type: str
    lat: Optional[float] = None
    lng: Optional[float] = None
    message: Optional[str] = None
    is_read: bool
    created_at: datetime

    model_config = {"from_attributes": True}

"""Emergency and SOS schemas."""

from pydantic import BaseModel
from typing import Optional, List, Any
from uuid import UUID
from datetime import datetime


class SOSTriggerRequest(BaseModel):
    lat: float
    lng: float
    emergency_type: str = "general"
    description: Optional[str] = None
    travel_direction: Optional[float] = None
    speed_kmh: Optional[float] = None
    current_route_id: Optional[UUID] = None
    device_info: Optional[dict] = None


class SOSStatusUpdate(BaseModel):
    status: str
    notes: Optional[str] = None


class SOSResponse(BaseModel):
    id: UUID
    emergency_type: str
    status: str
    lat: float
    lng: float
    address: Optional[str] = None
    nearest_police_station: Optional[dict] = None
    nearest_hospital: Optional[dict] = None
    police_eta_minutes: Optional[float] = None
    ambulance_eta_minutes: Optional[float] = None
    response_priority: Optional[str] = None
    ai_risk_analysis: Optional[dict] = None
    threat_level: Optional[float] = None
    guardian_alerts_sent: int = 0
    triggered_at: datetime

    model_config = {"from_attributes": True}


class EmergencyContactCreate(BaseModel):
    name: str
    phone: str
    email: Optional[str] = None
    contact_relationship: Optional[str] = None
    is_primary: bool = False
    notify_on_sos: bool = True
    notify_on_route_deviation: bool = False


class EmergencyContactResponse(BaseModel):
    id: UUID
    name: str
    phone: str
    email: Optional[str] = None
    contact_relationship: Optional[str] = None
    is_primary: bool
    notify_on_sos: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class NearbyServiceResponse(BaseModel):
    id: UUID
    name: str
    lat: float
    lng: float
    address: Optional[str] = None
    phone: Optional[str] = None
    distance_km: float
    eta_minutes: Optional[float] = None
    service_type: str  # police, hospital


class EmergencyHistoryResponse(BaseModel):
    total_count: int
    alerts: List[SOSResponse]

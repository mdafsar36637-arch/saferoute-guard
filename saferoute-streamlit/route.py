"""Route schemas with full safety metric breakdown."""

from pydantic import BaseModel
from typing import Optional, List, Any
from uuid import UUID
from datetime import datetime


class RouteRequest(BaseModel):
    source_lat: float
    source_lng: float
    dest_lat: float
    dest_lng: float
    source_address: Optional[str] = None
    dest_address: Optional[str] = None
    safety_mode: Optional[str] = "default"  # default, women_safety, night_mode, senior_citizen, flood_mode
    prefer: Optional[str] = "safest"  # fastest, shortest, safest


class RouteWaypointResponse(BaseModel):
    lat: float
    lng: float
    safety_score: Optional[float] = None
    risk_level: Optional[str] = None

    model_config = {"from_attributes": True}


class RouteMetrics(BaseModel):
    distance_km: float
    duration_minutes: float
    safety_score: float
    crime_risk_score: float
    accident_risk_score: float
    flood_risk_score: float
    lighting_score: float
    isolation_score: float
    construction_risk_score: float
    emergency_coverage_score: float
    police_reachability_score: float
    hospital_reachability_score: float


class RouteResponse(BaseModel):
    id: Optional[UUID] = None
    route_type: str
    source_address: Optional[str] = None
    dest_address: Optional[str] = None
    metrics: RouteMetrics
    risk_factors: List[str] = []
    geojson: Optional[Any] = None
    waypoints: List[RouteWaypointResponse] = []
    safety_mode_used: Optional[str] = None

    model_config = {"from_attributes": True}


class MultiRouteResponse(BaseModel):
    fastest: RouteResponse
    shortest: RouteResponse
    safest: RouteResponse
    recommended: str = "safest"  # Which route is recommended
    ai_summary: Optional[str] = None  # Gemini-powered route summary

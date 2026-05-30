"""Safety analytics and scoring schemas."""

from pydantic import BaseModel
from typing import Optional, List, Any
from datetime import datetime


class SafetyScoreRequest(BaseModel):
    lat: float
    lng: float
    radius_km: float = 0.5
    time_of_day: Optional[str] = None  # morning, afternoon, evening, night
    safety_mode: Optional[str] = "default"


class SafetyScoreResponse(BaseModel):
    overall_score: float  # 0-100, higher = safer
    crime_score: float
    accident_score: float
    flood_score: float
    lighting_score: float
    isolation_score: float
    construction_score: float
    emergency_response_score: float
    police_coverage_score: float
    hospital_access_score: float
    risk_level: str  # safe, moderate, caution, dangerous, critical
    risk_factors: List[str] = []
    recommendations: List[str] = []
    time_of_day: Optional[str] = None


class HeatmapDataPoint(BaseModel):
    lat: float
    lng: float
    intensity: float  # 0-1
    category: str


class HeatmapResponse(BaseModel):
    category: str  # crime, accident, flood, construction, safety
    data_points: List[HeatmapDataPoint]
    generated_at: datetime


class CityAnalyticsResponse(BaseModel):
    total_crimes_30d: int
    total_accidents_30d: int
    active_flood_zones: int
    active_construction_zones: int
    avg_safety_score: float
    safest_areas: List[dict]
    dangerous_areas: List[dict]
    police_coverage_pct: float
    hospital_coverage_pct: float


class FloodAlertResponse(BaseModel):
    zone_id: str
    zone_name: Optional[str]
    risk_level: str
    lat: float
    lng: float
    is_active_flood: bool
    drainage_quality: Optional[str]
    elevation_meters: Optional[float]
    recommendation: str

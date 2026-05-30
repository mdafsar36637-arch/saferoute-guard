"""Citizen report and dashboard schemas."""

from pydantic import BaseModel, Field
from typing import Optional, List, Any
from uuid import UUID
from datetime import datetime


class ReportCreate(BaseModel):
    category: str
    title: str = Field(..., min_length=3, max_length=255)
    description: str = Field(..., min_length=10)
    lat: float
    lng: float
    address: Optional[str] = None
    image_urls: List[str] = []
    video_urls: List[str] = []


class ReportUpdate(BaseModel):
    status: Optional[str] = None
    severity: Optional[str] = None
    assigned_department: Optional[str] = None
    is_verified: Optional[bool] = None


class ReportResponse(BaseModel):
    id: UUID
    user_id: UUID
    category: str
    suggested_category: Optional[str] = None
    severity: str
    status: str
    title: str
    description: str
    lat: float
    lng: float
    address: Optional[str] = None
    image_urls: List[str] = []
    video_urls: List[str] = []
    ai_summary: Optional[str] = None
    ai_recommendations: Optional[List[str]] = None
    is_verified: bool
    is_flagged_fake: bool
    priority_score: float
    assigned_department: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class CategorySuggestionRequest(BaseModel):
    description: str = Field(..., min_length=5)


class CategorySuggestionResponse(BaseModel):
    suggested_category: str
    confidence: float
    severity: str


class DashboardStats(BaseModel):
    total_reports: int
    active_reports: int
    resolved_reports: int
    critical_reports: int
    city_risk_score: float
    reports_by_category: dict[str, int]
    reports_by_department: dict[str, int]
    trend_last_7_days: List[dict[str, Any]]


class HeatmapPoint(BaseModel):
    lat: float
    lng: float
    weight: float
    category: Optional[str] = None


class PredictiveAlert(BaseModel):
    alert_type: str
    zone_name: str
    lat: float
    lng: float
    risk_score: float
    message: str
    factors: List[str]

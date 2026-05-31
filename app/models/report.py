import enum
import uuid
from datetime import datetime
from typing import Optional, List
from sqlalchemy import String, Float, Boolean, DateTime, Enum as SQLEnum, Integer, JSON, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class ReportCategory(str, enum.Enum):
    ACCIDENT = "accident"
    CRIME = "crime"
    FLOODING = "flooding"
    CONSTRUCTION = "construction"
    POTHOLE = "pothole"
    FIRE = "fire"
    MEDICAL = "medical"
    DAMAGED_ROAD = "damaged_road"
    GARBAGE = "garbage"
    WATER_LEAKAGE = "water_leakage"
    BROKEN_STREETLIGHT = "broken_streetlight"
    PUBLIC_SAFETY = "public_safety"
    TRAFFIC = "traffic"
    OTHER = "other"


class SeverityLevel(str, enum.Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ReportStatus(str, enum.Enum):
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    REJECTED = "rejected"
    DUPLICATE = "duplicate"


class IncidentStatus(str, enum.Enum):
    OPEN = "open"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CLOSED = "closed"


class CitizenReport(Base):
    __tablename__ = "citizen_reports"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    
    category: Mapped[ReportCategory] = mapped_column(SQLEnum(ReportCategory))
    suggested_category: Mapped[Optional[ReportCategory]] = mapped_column(SQLEnum(ReportCategory), nullable=True)
    severity: Mapped[SeverityLevel] = mapped_column(SQLEnum(SeverityLevel))
    status: Mapped[ReportStatus] = mapped_column(SQLEnum(ReportStatus), default=ReportStatus.SUBMITTED, index=True)
    
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(String(2000))
    address: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    
    lat: Mapped[float] = mapped_column(Float, index=True)
    lng: Mapped[float] = mapped_column(Float, index=True)
    
    image_urls: Mapped[List[str]] = mapped_column(JSON, default=list)
    video_urls: Mapped[List[str]] = mapped_column(JSON, default=list)
    
    ai_summary: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    ai_recommendations: Mapped[List[str]] = mapped_column(JSON, default=list)
    
    duplicate_of_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("citizen_reports.id"), nullable=True)
    is_flagged_fake: Mapped[bool] = mapped_column(Boolean, default=False)
    fake_score: Mapped[float] = mapped_column(Float, default=0.0)
    priority_score: Mapped[float] = mapped_column(Float, default=0.0)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    
    assigned_department: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("citizen_reports.id"), unique=True)
    
    status: Mapped[IncidentStatus] = mapped_column(SQLEnum(IncidentStatus), default=IncidentStatus.OPEN, index=True)
    department: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


__all__ = ["ReportCategory", "SeverityLevel", "ReportStatus", "IncidentStatus", "CitizenReport", "Incident"]

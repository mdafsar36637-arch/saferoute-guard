import enum
import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Float, DateTime, Enum as SQLEnum, JSON, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class RouteType(str, enum.Enum):
    SAFEST = "safest"
    FASTEST = "fastest"
    SHORTEST = "shortest"


class Route(Base):
    __tablename__ = "routes"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    
    source_lat: Mapped[float] = mapped_column(Float)
    source_lng: Mapped[float] = mapped_column(Float)
    source_address: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    
    dest_lat: Mapped[float] = mapped_column(Float)
    dest_lng: Mapped[float] = mapped_column(Float)
    dest_address: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    
    route_type: Mapped[RouteType] = mapped_column(SQLEnum(RouteType), default=RouteType.SAFEST)
    geojson: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    
    distance_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    duration_minutes: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    safety_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    crime_risk_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    accident_risk_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    flood_risk_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lighting_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    isolation_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    construction_risk_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    emergency_coverage_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    police_reachability_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    hospital_reachability_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    risk_factors: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    safety_mode_used: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


__all__ = ["Route", "RouteType"]

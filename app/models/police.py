"""Police Registration and Location Tracking models."""

import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Float, DateTime, Boolean, Enum as SQLEnum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
import enum


class PoliceStatus(str, enum.Enum):
    ONLINE = "online"
    OFFLINE = "offline"
    ON_PATROL = "on_patrol"
    RESPONDING = "responding"


class PoliceOfficer(Base):
    __tablename__ = "police_officers"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("users.id"), nullable=True, unique=True)
    
    badge_number: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str] = mapped_column(String(20))
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    station_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    station_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    station_lng: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    jurisdiction_radius_km: Mapped[float] = mapped_column(Float, default=10.0)
    
    status: Mapped[PoliceStatus] = mapped_column(SQLEnum(PoliceStatus), default=PoliceStatus.OFFLINE)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    
    current_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True, index=True)
    current_lng: Mapped[Optional[float]] = mapped_column(Float, nullable=True, index=True)
    last_location_update: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class UserLocation(Base):
    __tablename__ = "user_locations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    
    lat: Mapped[float] = mapped_column(Float, index=True)
    lng: Mapped[float] = mapped_column(Float, index=True)
    accuracy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class WomenSOS(Base):
    __tablename__ = "women_sos_alerts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    
    lat: Mapped[float] = mapped_column(Float, index=True)
    lng: Mapped[float] = mapped_column(Float, index=True)
    address: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    
    status: Mapped[str] = mapped_column(String(50), default="active")  # active, resolved, cancelled
    case_status: Mapped[str] = mapped_column(String(50), default="received")
    emergency_type: Mapped[str] = mapped_column(String(100), default="Women SOS")
    description: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    
    police_notified: Mapped[bool] = mapped_column(Boolean, default=False)
    guardians_notified: Mapped[bool] = mapped_column(Boolean, default=False)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


__all__ = ["PoliceOfficer", "UserLocation", "WomenSOS", "PoliceStatus"]

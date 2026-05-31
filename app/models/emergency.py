"""Emergency and SOS alert models."""

import uuid
from datetime import datetime
from typing import Optional, List
from sqlalchemy import String, Float, DateTime, Enum as SQLEnum, JSON, ForeignKey, Boolean
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
import enum


class SOSStatus(str, enum.Enum):
    ACTIVE = "active"
    RESPONDED = "responded"
    RESOLVED = "resolved"
    CANCELLED = "cancelled"


class EmergencyType(str, enum.Enum):
    ACCIDENT = "accident"
    MEDICAL = "medical"
    FIRE = "fire"
    CRIME = "crime"
    OTHER = "other"


class SOSAlert(Base):
    __tablename__ = "sos_alerts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    
    status: Mapped[SOSStatus] = mapped_column(SQLEnum(SOSStatus), default=SOSStatus.ACTIVE)
    emergency_type: Mapped[EmergencyType] = mapped_column(SQLEnum(EmergencyType))
    
    lat: Mapped[float] = mapped_column(Float, index=True)
    lng: Mapped[float] = mapped_column(Float, index=True)
    address: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    
    description: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    is_shared_live: Mapped[bool] = mapped_column(Boolean, default=False)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class EmergencyContact(Base):
    __tablename__ = "emergency_contacts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    
    name: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str] = mapped_column(String(20))
    relation: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


__all__ = ["SOSAlert", "EmergencyContact", "SOSStatus", "EmergencyType"]

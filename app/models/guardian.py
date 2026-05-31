"""Guardian Circle models for emergency alerts to trusted contacts."""

import uuid
from datetime import datetime
from typing import Optional, List
from sqlalchemy import Integer, String, DateTime, Enum as SQLEnum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
import enum


class AlertType(str, enum.Enum):
    SOS = "sos"
    LOCATION_SHARE = "location_share"
    SAFETY_CHECK = "safety_check"


class GuardianCircle(Base):
    __tablename__ = "guardian_circles"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), unique=True)
    
    name: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class GuardianMember(Base):
    __tablename__ = "guardian_members"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    circle_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("guardian_circles.id"))
    
    name: Mapped[str] = mapped_column(String(255))
    phone: Mapped[str] = mapped_column(String(20))
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    relation: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    priority: Mapped[int] = mapped_column(Integer, default=1)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class GuardianAlert(Base):
    __tablename__ = "guardian_alerts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    circle_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("guardian_circles.id"))
    
    alert_type: Mapped[AlertType] = mapped_column(SQLEnum(AlertType))
    message: Mapped[str] = mapped_column(String(1000))
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


__all__ = ["GuardianCircle", "GuardianMember", "GuardianAlert", "AlertType"]

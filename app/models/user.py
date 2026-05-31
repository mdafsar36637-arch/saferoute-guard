import enum
import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import String, Float, Boolean, DateTime, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class SafetyMode(str, enum.Enum):
    DEFAULT = "default"
    WOMEN_SAFETY = "women_safety"
    NIGHT_MODE = "night_mode"
    SENIOR_CITIZEN = "senior_citizen"
    FLOOD_MODE = "flood_mode"


class UserRole(str, enum.Enum):
    CITIZEN = "citizen"
    ADMIN = "admin"
    POLICE = "police"
    MUNICIPAL_OFFICER = "municipal_officer"
    EMERGENCY_RESPONDER = "emergency_responder"


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255))
    phone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    
    role: Mapped[UserRole] = mapped_column(SQLEnum(UserRole), default=UserRole.CITIZEN)
    safety_mode: Mapped[SafetyMode] = mapped_column(SQLEnum(SafetyMode), default=SafetyMode.DEFAULT)
    
    last_known_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    last_known_lng: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    location_updated_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    notification_token: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


__all__ = ["SafetyMode", "User", "UserRole"]

"""User safety and privacy preferences."""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), unique=True, index=True)

    emergency_message_template: Mapped[str] = mapped_column(
        String(1000),
        default="I need urgent help. Please track my live location and contact emergency services.",
    )
    location_sharing_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    sos_auto_alert_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    guardian_notifications_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    community_alerts_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    share_precise_location_with_community: Mapped[bool] = mapped_column(Boolean, default=False)
    preferred_emergency_radius_km: Mapped[float] = mapped_column(Float, default=5.0)
    privacy_notes: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


__all__ = ["UserPreference"]

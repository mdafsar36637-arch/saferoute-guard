import enum
from dataclasses import dataclass
from typing import Any


class SafetyMode(str, enum.Enum):
    DEFAULT = "default"
    CONSERVATIVE = "conservative"
    BALANCED = "balanced"


class UserRole(str, enum.Enum):
    USER = "user"
    ADMIN = "admin"
    POLICE = "police"
    MUNICIPAL_OFFICER = "municipal_officer"
    EMERGENCY_RESPONDER = "emergency_responder"


@dataclass
class User:
    id: Any = None
    email: str = ""
    full_name: str = ""
    phone: str | None = None
    role: UserRole | str = UserRole.USER
    safety_mode: SafetyMode | str = SafetyMode.DEFAULT
    last_known_lat: float | None = None
    last_known_lng: float | None = None
    hashed_password: str | None = None
    is_active: bool = True
    notification_token: str | None = None


__all__ = ["SafetyMode", "User", "UserRole"]

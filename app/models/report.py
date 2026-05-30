import enum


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


__all__ = ["ReportCategory", "SeverityLevel"]

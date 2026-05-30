import enum
from dataclasses import dataclass


class RouteType(str, enum.Enum):
    SAFEST = "safest"
    FASTEST = "fastest"
    SHORTEST = "shortest"


@dataclass
class Route:
    user_id: str = None
    source_lat: float = 0.0
    source_lng: float = 0.0
    dest_lat: float = 0.0
    dest_lng: float = 0.0
    source_address: str | None = None
    dest_address: str | None = None
    route_type: RouteType | None = None
    geojson: dict | None = None
    distance_km: float | None = None
    duration_minutes: float | None = None
    safety_score: float | None = None


__all__ = ["Route", "RouteType"]

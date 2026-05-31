"""Self-contained helpers for the local Streamlit demo app."""

from __future__ import annotations

import asyncio
import math
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx

from app.core.security import hash_password, verify_password
from app.models.report import ReportCategory, SeverityLevel
from app.models.user import SafetyMode

DEFAULT_LOCATION = {"lat": 28.6139, "lng": 77.2090, "label": "Delhi city center"}
UPLOAD_DIR = Path("uploads")
MAX_UPLOAD_SIZE_MB = 10

_USERS: dict[str, dict[str, Any]] = {}
_REPORTS: list["ReportRecord"] = []


@dataclass
class ReportRecord:
    id: str
    user_id: str
    category: str
    title: str
    description: str
    lat: float
    lng: float
    address: str | None = None
    image_urls: list[str] = field(default_factory=list)
    severity: str = SeverityLevel.MEDIUM.value
    status: str = "active"
    priority_score: float = 50.0
    ai_summary: str | None = None
    created_at: datetime = field(default_factory=datetime.utcnow)


def run_async(coro):
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop and loop.is_running():
        temp_loop = asyncio.new_event_loop()
        try:
            return temp_loop.run_until_complete(coro)
        finally:
            temp_loop.close()
    return asyncio.run(coro)


async def initialize_database() -> None:
    return None


def _user_to_session(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": user["id"],
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user.get("role", "user"),
        "safety_mode": user.get("safety_mode", SafetyMode.DEFAULT.value),
        "last_known_lat": user.get("last_known_lat"),
        "last_known_lng": user.get("last_known_lng"),
    }


async def register_user(
    email: str,
    password: str,
    full_name: str,
    phone: str | None = None,
) -> dict[str, Any]:
    email = email.lower().strip()
    if not email or not full_name.strip():
        raise ValueError("Email and full name are required")
    if email in _USERS:
        raise ValueError("Email already registered")
    user = {
        "id": str(uuid.uuid4()),
        "email": email,
        "full_name": full_name.strip(),
        "phone": phone.strip() if phone else None,
        "hashed_password": hash_password(password),
        "role": "user",
        "safety_mode": SafetyMode.DEFAULT.value,
        "last_known_lat": DEFAULT_LOCATION["lat"],
        "last_known_lng": DEFAULT_LOCATION["lng"],
    }
    _USERS[email] = user
    return _user_to_session(user)


async def authenticate_user(email: str, password: str) -> dict[str, Any]:
    user = _USERS.get(email.lower().strip())
    if not user or not verify_password(password, user["hashed_password"]):
        raise ValueError("Invalid email or password")
    return _user_to_session(user)


async def update_user_location(user_id: str, lat: float, lng: float) -> dict[str, Any]:
    user = _find_user(user_id)
    user["last_known_lat"] = lat
    user["last_known_lng"] = lng
    return _user_to_session(user)


async def update_safety_mode(user_id: str, safety_mode: str) -> dict[str, Any]:
    user = _find_user(user_id)
    user["safety_mode"] = safety_mode if safety_mode in safety_modes() else SafetyMode.DEFAULT.value
    return _user_to_session(user)


async def list_reports(user_id: str, limit: int = 50) -> list[ReportRecord]:
    return list(reversed(_REPORTS))[:limit]


async def create_report(
    user_id: str,
    category: str,
    title: str,
    description: str,
    lat: float,
    lng: float,
    address: str | None = None,
    image_urls: list[str] | None = None,
) -> ReportRecord:
    severity = _detect_severity(description)
    report = ReportRecord(
        id=str(uuid.uuid4()),
        user_id=user_id,
        category=category,
        title=title.strip(),
        description=description.strip(),
        lat=lat,
        lng=lng,
        address=address,
        image_urls=image_urls or [],
        severity=severity,
        priority_score={"critical": 95, "high": 80, "medium": 55, "low": 25}[severity],
        ai_summary=f"{category.replace('_', ' ').title()} report marked {severity}.",
    )
    _REPORTS.append(report)
    return report


async def suggest_category(description: str, title: str = "") -> dict[str, Any]:
    text = f"{title} {description}".lower()
    category = ReportCategory.OTHER.value
    for key, value in {
        "accident": ReportCategory.ACCIDENT.value,
        "crash": ReportCategory.ACCIDENT.value,
        "flood": ReportCategory.FLOODING.value,
        "water": ReportCategory.WATER_LEAKAGE.value,
        "pothole": ReportCategory.POTHOLE.value,
        "light": ReportCategory.BROKEN_STREETLIGHT.value,
        "crime": ReportCategory.CRIME.value,
        "fire": ReportCategory.FIRE.value,
        "traffic": ReportCategory.TRAFFIC.value,
    }.items():
        if key in text:
            category = value
            break
    return {"category": category, "confidence": 0.82, "severity": _detect_severity(text)}


async def dashboard_data(user_id: str) -> dict[str, Any]:
    reports = await list_reports(user_id, limit=5)
    critical = sum(1 for report in _REPORTS if report.severity == SeverityLevel.CRITICAL.value)
    return {
        "reports": reports,
        "stats": {
            "active_reports": len(_REPORTS),
            "critical_reports": critical,
            "total_reports": len(_REPORTS),
        },
        "safety": await calculate_safety(user_id, DEFAULT_LOCATION["lat"], DEFAULT_LOCATION["lng"]),
        "alerts": [],
    }


async def calculate_safety(
    user_id: str,
    lat: float,
    lng: float,
    safety_mode: str = "default",
) -> dict[str, Any]:
    nearby_reports = [
        report for report in _REPORTS if _distance_km(lat, lng, report.lat, report.lng) <= 3
    ]
    score = max(35.0, 88.0 - len(nearby_reports) * 8)
    return {
        "overall_score": score,
        "risk_level": "low" if score >= 75 else "medium" if score >= 55 else "high",
        "lighting_score": max(45.0, score - 5),
        "emergency_response_score": min(95.0, score + 7),
        "crime_score": max(20.0, score - 10),
        "accident_score": max(20.0, score - 6),
        "flood_score": max(20.0, score - 4),
        "isolation_score": max(20.0, score - 8),
        "construction_score": max(20.0, score - 3),
        "risk_factors": [f"{len(nearby_reports)} recent report(s) nearby"] if nearby_reports else [],
        "recommendations": ["Use well-lit main roads", "Share your route when travelling late"],
    }


async def generate_routes(
    user_id: str,
    source: dict[str, Any],
    destination: dict[str, Any],
    safety_mode: str = "default",
) -> dict[str, Any]:
    distance = _distance_km(source["lat"], source["lng"], destination["lat"], destination["lng"])
    base = max(distance, 0.5)

    def route(kind: str, multiplier: float, safety: float) -> dict[str, Any]:
        return {
            "metrics": {
                "distance_km": base * multiplier,
                "duration_minutes": base * multiplier * 4.5,
                "safety_score": safety,
                "crime_risk_score": 100 - safety,
                "accident_risk_score": max(5, 95 - safety),
                "flood_risk_score": max(5, 90 - safety),
                "lighting_score": min(95, safety + 8),
                "isolation_score": max(10, 85 - safety),
                "construction_risk_score": max(5, 80 - safety),
                "emergency_coverage_score": min(95, safety + 5),
                "police_reachability_score": min(95, safety + 3),
                "hospital_reachability_score": min(95, safety + 2),
            },
            "geojson": {
                "type": "LineString",
                "coordinates": [
                    [source["lng"], source["lat"]],
                    [destination["lng"], destination["lat"]],
                ],
            },
            "risk_factors": [] if kind == "safest" else ["Less safety-optimized than safest route"],
        }

    return {
        "safest": route("safest", 1.12, 88),
        "fastest": route("fastest", 1.0, 72),
        "shortest": route("shortest", 0.96, 68),
        "recommended": "safest",
    }


async def heatmap_points(user_id: str) -> list[dict[str, Any]]:
    return [
        {"lat": report.lat, "lng": report.lng, "weight": report.priority_score / 100, "category": report.category}
        for report in _REPORTS
    ]


async def geocode_place(query: str) -> dict[str, Any]:
    query = query.strip()
    if not query:
        raise ValueError("Enter a place, landmark, or address")
    params = {"q": query, "format": "jsonv2", "limit": "1"}
    headers = {"User-Agent": "SafeRouteGuardianAI/1.0 local Streamlit app"}
    async with httpx.AsyncClient(timeout=12.0, headers=headers) as client:
        res = await client.get("https://nominatim.openstreetmap.org/search", params=params)
    if res.status_code != 200:
        raise ValueError("Could not search for that destination")
    matches = res.json()
    if not matches:
        raise ValueError("Destination not found")
    match = matches[0]
    return {"lat": float(match["lat"]), "lng": float(match["lon"]), "label": match.get("display_name") or query}


def report_categories() -> list[str]:
    return [category.value for category in ReportCategory]


def safety_modes() -> list[str]:
    return [mode.value for mode in SafetyMode]


def save_uploaded_file(uploaded_file, user_id: str) -> str | None:
    if uploaded_file is None:
        return None
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    ext = Path(uploaded_file.name).suffix.lower()
    allowed = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".mp4", ".mov"}
    if ext not in allowed:
        raise ValueError("File type not allowed")
    data = uploaded_file.getbuffer()
    if len(data) > MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise ValueError("File too large")
    filename = f"{user_id}_{uuid.uuid4().hex}{ext}"
    path = UPLOAD_DIR / filename
    path.write_bytes(data)
    return f"/uploads/{filename}"


def _find_user(user_id: str) -> dict[str, Any]:
    for user in _USERS.values():
        if user["id"] == user_id:
            return user
    raise ValueError("User not found")


def _detect_severity(text: str) -> str:
    lowered = text.lower()
    if any(word in lowered for word in ["critical", "danger", "emergency", "fire", "attack"]):
        return SeverityLevel.CRITICAL.value
    if any(word in lowered for word in ["accident", "crime", "flood", "injury"]):
        return SeverityLevel.HIGH.value
    if any(word in lowered for word in ["broken", "blocked", "pothole", "traffic"]):
        return SeverityLevel.MEDIUM.value
    return SeverityLevel.LOW.value


def _distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    radius = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng / 2) ** 2
    )
    return radius * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

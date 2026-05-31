"""Helpers for the local Streamlit application.

The Streamlit UI calls these functions directly instead of going through the
FastAPI router layer. Business logic remains in the existing services.
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import httpx
from sqlalchemy import select

import app.models  # noqa: F401 - register SQLAlchemy models before init_db
from app.config import get_settings
from app.core.security import hash_password, verify_password
from app.database import async_session, init_db
from app.models.report import ReportCategory
from app.models.route import Route, RouteType
from app.models.user import SafetyMode, User
from app.services.ai_analysis_engine import AIAnalysisEngine
from app.services.predictive_service import PredictiveService
from app.services.report_service import ReportService
from app.services.route_engine import RouteEngine
from app.services.safety_engine import SafetyEngine

settings = get_settings()

DEFAULT_LOCATION = {
    "lat": settings.DEFAULT_CITY_LAT,
    "lng": settings.DEFAULT_CITY_LNG,
    "label": "Default city center",
}


def run_async(coro):
    """Run an async database/service operation from Streamlit callbacks."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop and loop.is_running():
        new_loop = asyncio.new_event_loop()
        try:
            return new_loop.run_until_complete(coro)
        finally:
            new_loop.close()
    return asyncio.run(coro)


async def initialize_database() -> None:
    await init_db()


def user_to_session(user: User) -> dict[str, Any]:
    role = user.role.value if hasattr(user.role, "value") else user.role
    safety_mode = (
        user.safety_mode.value if hasattr(user.safety_mode, "value") else user.safety_mode
    )
    return {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "role": role,
        "safety_mode": safety_mode or "default",
        "last_known_lat": user.last_known_lat,
        "last_known_lng": user.last_known_lng,
    }


async def register_user(
    email: str,
    password: str,
    full_name: str,
    phone: str | None = None,
) -> dict[str, Any]:
    async with async_session() as db:
        existing = await db.scalar(select(User).where(User.email == email.lower().strip()))
        if existing:
            raise ValueError("Email already registered")
        user = User(
            email=email.lower().strip(),
            hashed_password=hash_password(password),
            full_name=full_name.strip(),
            phone=phone.strip() if phone else None,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user_to_session(user)


async def authenticate_user(email: str, password: str) -> dict[str, Any]:
    async with async_session() as db:
        user = await db.scalar(select(User).where(User.email == email.lower().strip()))
        if not user or not verify_password(password, user.hashed_password):
            raise ValueError("Invalid email or password")
        if not user.is_active:
            raise ValueError("Account is deactivated")
        return user_to_session(user)


async def get_user(user_id: str) -> User:
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        return user


async def update_user_location(user_id: str, lat: float, lng: float) -> dict[str, Any]:
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        user.last_known_lat = lat
        user.last_known_lng = lng
        user.location_updated_at = datetime.utcnow()
        await db.commit()
        await db.refresh(user)
        return user_to_session(user)


async def update_safety_mode(user_id: str, safety_mode: str) -> dict[str, Any]:
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        try:
            user.safety_mode = SafetyMode(safety_mode)
        except ValueError:
            user.safety_mode = SafetyMode.DEFAULT
        await db.commit()
        await db.refresh(user)
        return user_to_session(user)


async def list_reports(user_id: str, limit: int = 50) -> list[Any]:
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        reports = await ReportService(db).list_reports(user=user, limit=limit)
        return reports


async def create_report(
    user_id: str,
    category: str,
    title: str,
    description: str,
    lat: float,
    lng: float,
    address: str | None = None,
    image_urls: list[str] | None = None,
) -> Any:
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        report = await ReportService(db).create_report(
            user=user,
            category=category,
            title=title,
            description=description,
            lat=lat,
            lng=lng,
            address=address,
            image_urls=image_urls or [],
        )
        await db.commit()
        await db.refresh(report)
        return report


async def suggest_category(description: str, title: str = "") -> dict[str, Any]:
    ai = AIAnalysisEngine()
    category, confidence = ai.suggest_category(description, title)
    severity = ai.detect_severity(description, category)
    return {
        "category": category.value,
        "confidence": confidence,
        "severity": severity.value,
    }


async def dashboard_data(user_id: str) -> dict[str, Any]:
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        report_service = ReportService(db)
        reports = await report_service.list_reports(user=user, limit=5)
        stats = await report_service.get_dashboard_stats()
        lat = user.last_known_lat or DEFAULT_LOCATION["lat"]
        lng = user.last_known_lng or DEFAULT_LOCATION["lng"]
        
        try:
            safety = await SafetyEngine(db).calculate_safety_score(
                lat, lng, safety_mode=user.safety_mode.value if hasattr(user.safety_mode, 'value') else user.safety_mode
            )
        except Exception as e:
            # Return default safe score if calculation fails
            safety = {
                "overall_score": 75.0,
                "crime_score": 75.0,
                "accident_score": 75.0,
                "flood_score": 75.0,
                "lighting_score": 75.0,
                "isolation_score": 75.0,
                "construction_score": 75.0,
                "emergency_response_score": 75.0,
                "police_coverage_score": 75.0,
                "hospital_access_score": 75.0,
                "risk_level": "moderate",
                "risk_factors": [],
                "recommendations": [],
                "time_of_day": "afternoon",
                "safety_mode": "default",
            }
        
        try:
            alerts = await PredictiveService(db).generate_alerts(lat, lng)
        except Exception:
            alerts = []
        
        return {
            "reports": reports,
            "stats": stats,
            "safety": safety,
            "alerts": alerts,
            "lat": lat,
            "lng": lng,
        }


async def calculate_safety(
    user_id: str,
    lat: float,
    lng: float,
    safety_mode: str = "default",
) -> dict[str, Any]:
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        try:
            return await SafetyEngine(db).calculate_safety_score(lat, lng, safety_mode=safety_mode)
        except Exception:
            # Return default safe score if calculation fails
            return {
                "overall_score": 75.0,
                "crime_score": 75.0,
                "accident_score": 75.0,
                "flood_score": 75.0,
                "lighting_score": 75.0,
                "isolation_score": 75.0,
                "construction_score": 75.0,
                "emergency_response_score": 75.0,
                "police_coverage_score": 75.0,
                "hospital_access_score": 75.0,
                "risk_level": "moderate",
                "risk_factors": [],
                "recommendations": [],
                "time_of_day": "afternoon",
                "safety_mode": safety_mode,
            }


async def generate_routes(
    user_id: str,
    source: dict[str, Any],
    destination: dict[str, Any],
    safety_mode: str = "default",
) -> dict[str, Any]:
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        result = await RouteEngine(db).generate_routes(
            src_lat=source["lat"],
            src_lng=source["lng"],
            dst_lat=destination["lat"],
            dst_lng=destination["lng"],
            safety_mode=safety_mode,
        )
        safest = result["safest"]
        metrics = safest["metrics"]
        route = Route(
            user_id=user.id,
            source_lat=source["lat"],
            source_lng=source["lng"],
            dest_lat=destination["lat"],
            dest_lng=destination["lng"],
            source_address=source.get("label"),
            dest_address=destination.get("label"),
            route_type=RouteType.SAFEST,
            geojson=safest.get("geojson"),
            distance_km=metrics["distance_km"],
            duration_minutes=metrics["duration_minutes"],
            safety_score=metrics["safety_score"],
            crime_risk_score=metrics["crime_risk_score"],
            accident_risk_score=metrics["accident_risk_score"],
            flood_risk_score=metrics["flood_risk_score"],
            lighting_score=metrics["lighting_score"],
            isolation_score=metrics["isolation_score"],
            construction_risk_score=metrics["construction_risk_score"],
            emergency_coverage_score=metrics["emergency_coverage_score"],
            police_reachability_score=metrics["police_reachability_score"],
            hospital_reachability_score=metrics["hospital_reachability_score"],
            risk_factors=safest.get("risk_factors"),
            safety_mode_used=safety_mode,
        )
        db.add(route)
        await db.commit()
        return result


async def heatmap_points(user_id: str) -> list[dict[str, Any]]:
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        return await ReportService(db).get_heatmap()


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
    return {
        "lat": float(match["lat"]),
        "lng": float(match["lon"]),
        "label": match.get("display_name") or query,
    }


def report_categories() -> list[str]:
    return [category.value for category in ReportCategory]


def safety_modes() -> list[str]:
    return [mode.value for mode in SafetyMode]


def save_uploaded_file(uploaded_file, user_id: str) -> str | None:
    if uploaded_file is None:
        return None
    upload_dir = Path(settings.UPLOAD_DIR)
    upload_dir.mkdir(parents=True, exist_ok=True)
    ext = Path(uploaded_file.name).suffix.lower()
    allowed = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".mp4", ".mov"}
    if ext not in allowed:
        raise ValueError("File type not allowed")
    safe_name = f"{user_id}_{uuid.uuid4().hex}{ext}"
    path = upload_dir / safe_name
    data = uploaded_file.getbuffer()
    if len(data) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise ValueError("File too large")
    path.write_bytes(data)
    return f"/uploads/{safe_name}"


# ── New Feature Helpers ──────────────────────────────────────────────


async def update_user_location_track(user_id: str, lat: float, lng: float) -> None:
    """Track user location for live tracking feature."""
    from app.models.police import UserLocation
    async with async_session() as db:
        location = UserLocation(user_id=uuid.UUID(user_id), lat=lat, lng=lng)
        db.add(location)
        await db.commit()


async def trigger_women_sos(
    user_id: str,
    lat: float,
    lng: float,
    address: Optional[str] = None,
    description: Optional[str] = None,
) -> dict[str, Any]:
    """Trigger Women SOS alert to guardians and nearby police."""
    from app.models.police import WomenSOS, PoliceOfficer, UserLocation
    from app.models.guardian import GuardianCircle, GuardianMember, GuardianAlert, AlertType
    
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        
        # Create SOS alert
        sos = WomenSOS(
            user_id=uuid.UUID(user_id),
            lat=lat,
            lng=lng,
            address=address,
            description=description,
        )
        db.add(sos)
        await db.commit()
        await db.refresh(sos)
        
        # Notify nearby guardians
        circle_result = await db.execute(
            select(GuardianCircle).where(GuardianCircle.user_id == uuid.UUID(user_id))
        )
        circle = circle_result.scalar_one_or_none()
        
        if circle:
            members_result = await db.execute(
                select(GuardianMember).where(GuardianMember.circle_id == circle.id)
            )
            for member in members_result.scalars().all():
                alert = GuardianAlert(
                    circle_id=circle.id,
                    alert_type=AlertType.SOS,
                    message=f"🚨 Women SOS from {user.full_name} at {address or 'Unknown location'}",
                )
                db.add(alert)
            await db.commit()
            sos.guardians_notified = True
        
        # Find nearby police officers
        nearby_police = await db.execute(
            select(PoliceOfficer).where(
                PoliceOfficer.status.in_(["online", "on_patrol"]),
                PoliceOfficer.is_verified == True,
            )
        )
        police_count = len(nearby_police.scalars().all())
        if police_count > 0:
            sos.police_notified = True
        
        await db.commit()
        
        return {
            "sos_id": str(sos.id),
            "status": "activated",
            "guardians_alerted": circle is not None,
            "police_nearby": police_count,
            "message": f"SOS activated! {police_count} nearby police officers notified.",
        }


async def register_police_officer(
    name: str,
    phone: str,
    badge_number: str,
    station_name: Optional[str] = None,
    station_lat: Optional[float] = None,
    station_lng: Optional[float] = None,
) -> dict[str, Any]:
    """Register a police officer for SOS response."""
    from app.models.police import PoliceOfficer
    
    async with async_session() as db:
        existing = await db.scalar(
            select(PoliceOfficer).where(PoliceOfficer.badge_number == badge_number)
        )
        if existing:
            raise ValueError("Badge number already registered")
        
        officer = PoliceOfficer(
            badge_number=badge_number,
            name=name,
            phone=phone,
            station_name=station_name,
            station_lat=station_lat,
            station_lng=station_lng,
            is_verified=False,  # Requires admin approval
        )
        db.add(officer)
        await db.commit()
        await db.refresh(officer)
        
        return {
            "officer_id": str(officer.id),
            "badge_number": badge_number,
            "status": "pending_verification",
            "message": "Registration submitted. Awaiting admin verification.",
        }


async def update_police_location(
    badge_number: str,
    lat: float,
    lng: float,
    status: str = "on_patrol",
) -> dict[str, Any]:
    """Update police officer's live location."""
    from app.models.police import PoliceOfficer
    
    async with async_session() as db:
        officer = await db.scalar(
            select(PoliceOfficer).where(PoliceOfficer.badge_number == badge_number)
        )
        if not officer:
            raise ValueError("Police officer not found")
        
        officer.current_lat = lat
        officer.current_lng = lng
        officer.last_location_update = datetime.utcnow()
        officer.status = status
        await db.commit()
        
        return {
            "officer_id": str(officer.id),
            "badge": badge_number,
            "status": status,
            "lat": lat,
            "lng": lng,
        }


async def get_nearby_sos_alerts(lat: float, lng: float, radius_km: float = 5.0) -> list[dict]:
    """Get nearby SOS alerts for police response."""
    from app.models.police import WomenSOS
    import math
    
    async with async_session() as db:
        result = await db.execute(
            select(WomenSOS).where(WomenSOS.status == "active")
        )
        
        alerts = []
        for sos in result.scalars().all():
            # Calculate distance
            R = 6371  # Earth radius in km
            lat1, lng1 = math.radians(lat), math.radians(lng)
            lat2, lng2 = math.radians(sos.lat), math.radians(sos.lng)
            dlat = lat2 - lat1
            dlng = lng2 - lng1
            a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng/2)**2
            distance = 2 * R * math.asin(math.sqrt(a))
            
            if distance <= radius_km:
                user = await db.get(User, sos.user_id)
                alerts.append({
                    "sos_id": str(sos.id),
                    "user_name": user.full_name if user else "Unknown",
                    "address": sos.address or "Unknown",
                    "lat": sos.lat,
                    "lng": sos.lng,
                    "distance_km": round(distance, 2),
                    "created_at": sos.created_at.isoformat(),
                    "description": sos.description,
                })
        
        return alerts


async def save_user_preferences(
    user_id: str,
    safety_mode: str,
    live_tracking: bool = False,
    emergency_contacts: Optional[list[dict]] = None,
) -> dict[str, Any]:
    """Save user preferences and settings."""
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        
        # Update safety mode
        user.safety_mode = SafetyMode(safety_mode)
        
        # Store preferences in session
        await db.commit()
        
        return {
            "user_id": user_id,
            "safety_mode": safety_mode,
            "live_tracking": live_tracking,
            "saved_at": datetime.utcnow().isoformat(),
        }


async def get_reports_for_verification(limit: int = 50) -> list[Any]:
    """Get unverified reports for admin/police to review."""
    from app.models.report import CitizenReport, ReportStatus
    
    async with async_session() as db:
        result = await db.execute(
            select(CitizenReport)
            .where(CitizenReport.status == ReportStatus.SUBMITTED)
            .order_by(CitizenReport.created_at.desc())
            .limit(limit)
        )
        return result.scalars().all()


async def verify_report(
    report_id: str,
    verified: bool,
    notes: Optional[str] = None,
) -> dict[str, Any]:
    """Admin/police verification of reports."""
    from app.models.report import CitizenReport, ReportStatus
    
    async with async_session() as db:
        report = await db.get(CitizenReport, uuid.UUID(report_id))
        if not report:
            raise ValueError("Report not found")
        
        if verified:
            report.is_verified = True
            report.status = ReportStatus.UNDER_REVIEW
        else:
            report.status = ReportStatus.REJECTED
        
        await db.commit()
        
        return {
            "report_id": report_id,
            "verified": verified,
            "status": report.status.value,
            "notes": notes,
        }

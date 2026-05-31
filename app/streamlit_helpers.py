"""Helpers used directly by the Streamlit application."""

from __future__ import annotations

import asyncio
import math
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import func, select, text

import app.models  # noqa: F401 - register SQLAlchemy models before init_db
from app.config import get_settings
from app.core.security import hash_password, verify_password
from app.database import async_session, engine, init_db
from app.models.guardian import AlertType, GuardianAlert, GuardianCircle, GuardianMember
from app.models.notification import Notification, NotificationChannel, NotificationType
from app.models.police import PoliceOfficer, PoliceStatus, UserLocation, WomenSOS
from app.models.preferences import UserPreference
from app.models.report import CitizenReport, ReportCategory, ReportStatus, SeverityLevel
from app.models.route import Route, RouteType
from app.models.user import SafetyMode, User, UserRole
from app.services.ai_analysis_engine import AIAnalysisEngine
from app.services.route_engine import RouteEngine
from app.services.safety_engine import SafetyEngine

settings = get_settings()

DEFAULT_LOCATION = {
    "lat": settings.DEFAULT_CITY_LAT,
    "lng": settings.DEFAULT_CITY_LNG,
    "label": "Default city center",
}


def run_async(coro):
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


def _enum_value(value: Any) -> str:
    return value.value if hasattr(value, "value") else str(value)


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    radius = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    d_lat = math.radians(lat2 - lat1)
    d_lng = math.radians(lng2 - lng1)
    a = math.sin(d_lat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(d_lng / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


async def _ensure_sqlite_columns() -> None:
    if "sqlite" not in settings.DATABASE_URL:
        return
    additions = {
        "guardian_members": [
            ("priority", "INTEGER DEFAULT 1"),
        ],
        "police_officers": [
            ("email", "VARCHAR(255)"),
            ("jurisdiction_radius_km", "FLOAT DEFAULT 10.0"),
        ],
        "women_sos_alerts": [
            ("case_status", "VARCHAR(50) DEFAULT 'received'"),
            ("emergency_type", "VARCHAR(100) DEFAULT 'Women SOS'"),
        ],
    }
    async with engine.begin() as conn:
        for table_name, columns in additions.items():
            existing = await conn.execute(text(f"PRAGMA table_info({table_name})"))
            names = {row[1] for row in existing.fetchall()}
            for column_name, ddl in columns:
                if column_name not in names:
                    await conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {ddl}"))


async def initialize_database() -> None:
    await init_db()
    await _ensure_sqlite_columns()


def user_to_session(user: User) -> dict[str, Any]:
    return {
        "id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "phone": user.phone,
        "role": _enum_value(user.role),
        "safety_mode": _enum_value(user.safety_mode) or "default",
        "last_known_lat": user.last_known_lat,
        "last_known_lng": user.last_known_lng,
        "location_updated_at": user.location_updated_at,
    }


async def register_user(email: str, password: str, full_name: str, phone: str | None = None) -> dict[str, Any]:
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
        await db.flush()
        db.add(UserPreference(user_id=user.id))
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


async def update_profile(user_id: str, full_name: str, phone: str | None, safety_mode: str) -> dict[str, Any]:
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        user.full_name = full_name.strip()
        user.phone = phone.strip() if phone else None
        user.safety_mode = SafetyMode(safety_mode)
        await db.commit()
        await db.refresh(user)
        return user_to_session(user)


async def update_user_location(user_id: str, lat: float, lng: float, accuracy: float | None = None) -> dict[str, Any]:
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        user.last_known_lat = lat
        user.last_known_lng = lng
        user.location_updated_at = datetime.utcnow()
        db.add(UserLocation(user_id=user.id, lat=lat, lng=lng, accuracy=accuracy))
        await db.commit()
        await db.refresh(user)
        return user_to_session(user)


async def update_safety_mode(user_id: str, safety_mode: str) -> dict[str, Any]:
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        user.safety_mode = SafetyMode(safety_mode)
        await db.commit()
        await db.refresh(user)
        return user_to_session(user)


async def list_reports(user_id: str, limit: int = 50, all_reports: bool = False) -> list[CitizenReport]:
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        stmt = select(CitizenReport).order_by(CitizenReport.created_at.desc()).limit(limit)
        if not all_reports and _enum_value(user.role) == UserRole.CITIZEN.value:
            stmt = stmt.where(CitizenReport.user_id == user.id)
        result = await db.execute(stmt)
        return list(result.scalars().all())


async def create_report(
    user_id: str,
    category: str,
    title: str,
    description: str,
    lat: float,
    lng: float,
    address: str | None = None,
    image_urls: list[str] | None = None,
) -> CitizenReport:
    ai = AIAnalysisEngine()
    cat = ReportCategory(category)
    severity = ai.detect_severity(description, cat)
    summary = ai.summarize_report(title, description) if hasattr(ai, "summarize_report") else None
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        report = CitizenReport(
            user_id=user.id,
            category=cat,
            severity=severity,
            status=ReportStatus.SUBMITTED,
            title=title.strip(),
            description=description.strip(),
            lat=lat,
            lng=lng,
            address=address,
            image_urls=image_urls or [],
            ai_summary=summary,
            priority_score=90 if severity == SeverityLevel.CRITICAL else 60,
        )
        db.add(report)
        await db.commit()
        await db.refresh(report)
        return report


async def suggest_category(description: str, title: str = "") -> dict[str, Any]:
    ai = AIAnalysisEngine()
    category, confidence = ai.suggest_category(description, title)
    severity = ai.detect_severity(description, category)
    return {"category": category.value, "confidence": confidence, "severity": severity.value}


async def dashboard_data(user_id: str) -> dict[str, Any]:
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        reports_result = await db.execute(
            select(CitizenReport)
            .where(CitizenReport.user_id == user.id)
            .order_by(CitizenReport.created_at.desc())
            .limit(5)
        )
        reports = list(reports_result.scalars().all())
        active_reports = await db.scalar(select(func.count()).select_from(CitizenReport))
        critical_reports = await db.scalar(
            select(func.count()).select_from(CitizenReport).where(CitizenReport.severity == SeverityLevel.CRITICAL)
        )
        lat = user.last_known_lat or DEFAULT_LOCATION["lat"]
        lng = user.last_known_lng or DEFAULT_LOCATION["lng"]
        safety = await calculate_safety(user_id, lat, lng, _enum_value(user.safety_mode))
        alerts = await list_my_notifications(user_id, unread_only=True, limit=5)
        return {
            "reports": reports,
            "stats": {"active_reports": active_reports or 0, "critical_reports": critical_reports or 0},
            "safety": safety,
            "alerts": [{"zone_name": n.title, "message": n.message} for n in alerts],
            "lat": lat,
            "lng": lng,
        }


async def calculate_safety(user_id: str, lat: float, lng: float, safety_mode: str = "default") -> dict[str, Any]:
    async with async_session() as db:
        verified = await db.scalar(
            select(func.count())
            .select_from(CitizenReport)
            .where(CitizenReport.is_verified.is_(True))
        ) or 0
        nearby_verified = 0
        result = await db.execute(select(CitizenReport).where(CitizenReport.is_verified.is_(True)).limit(200))
        for report in result.scalars().all():
            if _haversine_km(lat, lng, report.lat, report.lng) <= 2:
                nearby_verified += 1
        try:
            raw = await SafetyEngine(db).calculate_safety_score(lat, lng, safety_mode=safety_mode)
        except Exception:
            raw = {}
        base = raw.get("overall_score") or raw.get("safety_score") or 75.0
        adjusted = max(0.0, min(100.0, float(base) - nearby_verified * 6))
        return {
            "overall_score": adjusted,
            "risk_level": "high" if adjusted < 45 else "moderate" if adjusted < 75 else "low",
            "lighting_score": raw.get("lighting_score", 75.0),
            "emergency_response_score": raw.get("emergency_response_score") or raw.get("emergency_coverage_score", 75.0),
            "crime_score": 100 - raw.get("crime_risk_score", 20),
            "accident_score": 100 - raw.get("accident_risk_score", 15),
            "flood_score": 100 - raw.get("flood_risk_score", 5),
            "isolation_score": raw.get("isolation_score", 75.0),
            "construction_score": 100 - raw.get("construction_risk_score", 15),
            "risk_factors": [f"{nearby_verified} verified report(s) nearby"] if nearby_verified else [],
            "recommendations": ["Verified reports are weighted strongly in this area."] if verified else [],
        }


def _normalize_route_result(result: dict[str, Any], distance: float, geojson: dict[str, Any]) -> dict[str, Any]:
    """Ensure route engines always return the shape expected by the Streamlit UI."""
    result = result or {}
    safest = result.get("safest") or {}
    safest_metrics = {
        "distance_km": distance,
        "duration_minutes": distance / 25 * 60 if distance else 10.0,
        "safety_score": 75,
        "crime_risk_score": 20,
        "accident_risk_score": 15,
        "flood_risk_score": 5,
        "lighting_score": 75,
        "isolation_score": 40,
        "construction_risk_score": 15,
        "emergency_coverage_score": 80,
        "police_reachability_score": 80,
        "hospital_reachability_score": 80,
        **(safest.get("metrics") or {}),
    }
    safest_route = {
        "geojson": safest.get("geojson") or geojson,
        "metrics": safest_metrics,
        "risk_factors": safest.get("risk_factors") or [],
    }
    fastest_metrics = {
        **safest_metrics,
        "duration_minutes": safest_metrics["duration_minutes"] * 0.85,
        "safety_score": max(0, safest_metrics["safety_score"] - 8),
    }
    shortest_metrics = {
        **safest_metrics,
        "distance_km": safest_metrics["distance_km"] * 0.95,
        "duration_minutes": safest_metrics["duration_minutes"] * 0.9,
        "safety_score": max(0, safest_metrics["safety_score"] - 12),
    }
    return {
        "recommended": result.get("recommended") or "safest",
        "safest": safest_route,
        "fastest": {
            "geojson": (result.get("fastest") or {}).get("geojson") or geojson,
            "metrics": {**fastest_metrics, **((result.get("fastest") or {}).get("metrics") or {})},
            "risk_factors": (result.get("fastest") or {}).get("risk_factors") or ["Lower safety score than safest route"],
        },
        "shortest": {
            "geojson": (result.get("shortest") or {}).get("geojson") or geojson,
            "metrics": {**shortest_metrics, **((result.get("shortest") or {}).get("metrics") or {})},
            "risk_factors": (result.get("shortest") or {}).get("risk_factors") or ["May include less populated streets"],
        },
    }


async def generate_routes(user_id: str, source: dict[str, Any], destination: dict[str, Any], safety_mode: str = "default") -> dict[str, Any]:
    async with async_session() as db:
        distance = _haversine_km(source["lat"], source["lng"], destination["lat"], destination["lng"])
        geojson = {"type": "LineString", "coordinates": [[source["lng"], source["lat"]], [destination["lng"], destination["lat"]]]}
        try:
            result = await RouteEngine(db).generate_routes(source["lat"], source["lng"], destination["lat"], destination["lng"], safety_mode)
        except Exception:
            metrics = {
                "distance_km": distance,
                "duration_minutes": distance / 25 * 60,
                "safety_score": 75,
                "crime_risk_score": 20,
                "accident_risk_score": 15,
                "flood_risk_score": 5,
                "lighting_score": 75,
                "isolation_score": 40,
                "construction_risk_score": 15,
                "emergency_coverage_score": 80,
                "police_reachability_score": 80,
                "hospital_reachability_score": 80,
            }
            result = {
                "recommended": "safest",
                "safest": {"geojson": geojson, "metrics": metrics, "risk_factors": []},
                "fastest": {"geojson": geojson, "metrics": {**metrics, "duration_minutes": metrics["duration_minutes"] * 0.85}, "risk_factors": []},
                "shortest": {"geojson": geojson, "metrics": {**metrics, "distance_km": distance * 0.95}, "risk_factors": []},
            }
        result = _normalize_route_result(result, distance, geojson)
        db.add(
            Route(
                user_id=uuid.UUID(user_id),
                source_lat=source["lat"],
                source_lng=source["lng"],
                dest_lat=destination["lat"],
                dest_lng=destination["lng"],
                route_type=RouteType.SAFEST,
                geojson=result["safest"].get("geojson"),
                distance_km=result["safest"]["metrics"]["distance_km"],
                duration_minutes=result["safest"]["metrics"]["duration_minutes"],
                safety_score=result["safest"]["metrics"]["safety_score"],
                safety_mode_used=safety_mode,
            )
        )
        await db.commit()
        return result


async def heatmap_points(user_id: str) -> list[dict[str, Any]]:
    async with async_session() as db:
        result = await db.execute(select(CitizenReport).limit(250))
        return [
            {"lat": report.lat, "lng": report.lng, "weight": 1.0 if report.is_verified else 0.45, "category": report.category.value}
            for report in result.scalars().all()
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
        raise ValueError("Could not search for that location")
    matches = res.json()
    if not matches:
        raise ValueError("Location not found")
    match = matches[0]
    return {"lat": float(match["lat"]), "lng": float(match["lon"]), "label": match.get("display_name") or query}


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
    if ext not in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".mp4", ".mov"}:
        raise ValueError("File type not allowed")
    data = uploaded_file.getbuffer()
    if len(data) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise ValueError("File too large")
    path = upload_dir / f"{user_id}_{uuid.uuid4().hex}{ext}"
    path.write_bytes(data)
    return f"/uploads/{path.name}"


async def get_user_preferences(user_id: str) -> UserPreference:
    async with async_session() as db:
        pref = await db.scalar(select(UserPreference).where(UserPreference.user_id == uuid.UUID(user_id)))
        if not pref:
            pref = UserPreference(user_id=uuid.UUID(user_id))
            db.add(pref)
            await db.commit()
            await db.refresh(pref)
        return pref


async def save_user_preferences(user_id: str, **values: Any) -> dict[str, Any]:
    async with async_session() as db:
        pref = await db.scalar(select(UserPreference).where(UserPreference.user_id == uuid.UUID(user_id)))
        if not pref:
            pref = UserPreference(user_id=uuid.UUID(user_id))
            db.add(pref)
        for key, value in values.items():
            if hasattr(pref, key):
                setattr(pref, key, value)
        await db.commit()
        return {"saved_at": datetime.utcnow().isoformat()}


async def list_guardians(user_id: str) -> list[GuardianMember]:
    async with async_session() as db:
        circle = await _get_or_create_circle(db, uuid.UUID(user_id))
        result = await db.execute(select(GuardianMember).where(GuardianMember.circle_id == circle.id).order_by(GuardianMember.priority, GuardianMember.created_at))
        return list(result.scalars().all())


async def _get_or_create_circle(db, user_id: uuid.UUID) -> GuardianCircle:
    circle = await db.scalar(select(GuardianCircle).where(GuardianCircle.user_id == user_id))
    if not circle:
        circle = GuardianCircle(user_id=user_id, name="Emergency Guardians")
        db.add(circle)
        await db.flush()
    return circle


async def add_guardian(user_id: str, name: str, phone: str, email: str | None, relation: str | None, priority: int) -> dict[str, Any]:
    if not name.strip() or not phone.strip():
        raise ValueError("Guardian name and phone are required")
    async with async_session() as db:
        circle = await _get_or_create_circle(db, uuid.UUID(user_id))
        member = GuardianMember(
            circle_id=circle.id,
            name=name.strip(),
            phone=phone.strip(),
            email=email.strip() if email else None,
            relation=relation.strip() if relation else None,
            priority=max(1, int(priority)),
        )
        db.add(member)
        await db.commit()
        return {"id": str(member.id)}


async def update_guardian(
    user_id: str,
    guardian_id: str,
    name: str,
    phone: str,
    email: str | None,
    relation: str | None,
    priority: int,
) -> dict[str, Any]:
    if not name.strip() or not phone.strip():
        raise ValueError("Guardian name and phone are required")
    async with async_session() as db:
        circle = await _get_or_create_circle(db, uuid.UUID(user_id))
        member = await db.get(GuardianMember, uuid.UUID(guardian_id))
        if not member or member.circle_id != circle.id:
            raise ValueError("Guardian not found")
        member.name = name.strip()
        member.phone = phone.strip()
        member.email = email.strip() if email else None
        member.relation = relation.strip() if relation else None
        member.priority = max(1, int(priority))
        await db.commit()
        return {"id": str(member.id)}


async def delete_guardian(user_id: str, guardian_id: str) -> None:
    async with async_session() as db:
        circle = await _get_or_create_circle(db, uuid.UUID(user_id))
        member = await db.get(GuardianMember, uuid.UUID(guardian_id))
        if member and member.circle_id == circle.id:
            await db.delete(member)
            await db.commit()


async def list_police(limit: int = 100) -> list[PoliceOfficer]:
    async with async_session() as db:
        result = await db.execute(select(PoliceOfficer).order_by(PoliceOfficer.created_at.desc()).limit(limit))
        return list(result.scalars().all())


async def register_police_officer(name: str, station_name: str, badge_number: str, phone: str, email: str, station_lat: float, station_lng: float, radius_km: float) -> dict[str, Any]:
    async with async_session() as db:
        existing = await db.scalar(select(PoliceOfficer).where(PoliceOfficer.badge_number == badge_number.strip()))
        if existing:
            raise ValueError("Badge ID already registered")
        officer = PoliceOfficer(
            badge_number=badge_number.strip(),
            name=name.strip(),
            phone=phone.strip(),
            email=email.strip() if email else None,
            station_name=station_name.strip(),
            station_lat=station_lat,
            station_lng=station_lng,
            current_lat=station_lat,
            current_lng=station_lng,
            jurisdiction_radius_km=radius_km,
            status=PoliceStatus.ON_PATROL,
            is_verified=False,
        )
        db.add(officer)
        await db.commit()
        await db.refresh(officer)
        return {"officer_id": str(officer.id), "status": "pending_verification"}


async def verify_police_officer(officer_id: str, verified: bool) -> dict[str, Any]:
    async with async_session() as db:
        officer = await db.get(PoliceOfficer, uuid.UUID(officer_id))
        if not officer:
            raise ValueError("Officer not found")
        officer.is_verified = verified
        await db.commit()
        return {"verified": verified}


async def get_reports_for_verification(limit: int = 100) -> list[CitizenReport]:
    async with async_session() as db:
        result = await db.execute(select(CitizenReport).order_by(CitizenReport.created_at.desc()).limit(limit))
        return list(result.scalars().all())


async def verify_report(report_id: str, status: str, notes: str | None = None) -> dict[str, Any]:
    async with async_session() as db:
        report = await db.get(CitizenReport, uuid.UUID(report_id))
        if not report:
            raise ValueError("Report not found")
        if status == "verified":
            report.is_verified = True
            report.status = ReportStatus.UNDER_REVIEW
        elif status == "rejected":
            report.is_verified = False
            report.status = ReportStatus.REJECTED
            report.ai_summary = f"Rejected: {notes or 'No reason provided'}"
        else:
            report.status = ReportStatus.UNDER_REVIEW
        await db.commit()
        return {"report_id": report_id, "status": status}


def _maps_url(lat: float, lng: float) -> str:
    return f"https://www.google.com/maps?q={lat:.6f},{lng:.6f}"


async def trigger_women_sos(user_id: str, lat: float, lng: float, message: str | None = None) -> dict[str, Any]:
    async with async_session() as db:
        user = await db.get(User, uuid.UUID(user_id))
        if not user:
            raise ValueError("User not found")
        pref = await db.scalar(select(UserPreference).where(UserPreference.user_id == user.id))
        circle = await _get_or_create_circle(db, user.id)
        sos = WomenSOS(
            user_id=user.id,
            lat=lat,
            lng=lng,
            address=_maps_url(lat, lng),
            description=message or (pref.emergency_message_template if pref else None),
            emergency_type="Women SOS",
        )
        db.add(sos)
        await db.flush()
        guardians = (await db.execute(select(GuardianMember).where(GuardianMember.circle_id == circle.id))).scalars().all()
        guardian_message = (
            f"Women SOS from {user.full_name}. Location: {_maps_url(lat, lng)}. "
            f"Time: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}. {message or ''}"
        )
        if guardians and (not pref or pref.guardian_notifications_enabled):
            db.add(GuardianAlert(circle_id=circle.id, alert_type=AlertType.SOS, message=guardian_message))
            sos.guardians_notified = True
        police_result = await db.execute(select(PoliceOfficer).where(PoliceOfficer.is_verified.is_(True)))
        nearby_police = []
        for officer in police_result.scalars().all():
            p_lat = officer.current_lat or officer.station_lat
            p_lng = officer.current_lng or officer.station_lng
            if p_lat is None or p_lng is None:
                continue
            distance = _haversine_km(lat, lng, p_lat, p_lng)
            if distance <= (officer.jurisdiction_radius_km or settings.POLICE_SEARCH_RADIUS_KM):
                nearby_police.append({"name": officer.name, "station": officer.station_name, "lat": p_lat, "lng": p_lng, "distance_km": round(distance, 2)})
        sos.police_notified = bool(nearby_police)
        community_count = 0
        if not pref or pref.community_alerts_enabled:
            radius = pref.preferred_emergency_radius_km if pref else settings.SOS_ALERT_RADIUS_KM
            active_users = await db.execute(select(User).where(User.id != user.id, User.last_known_lat.is_not(None), User.last_known_lng.is_not(None)))
            for nearby_user in active_users.scalars().all():
                distance = _haversine_km(lat, lng, nearby_user.last_known_lat, nearby_user.last_known_lng)
                if distance <= radius:
                    community_count += 1
                    db.add(Notification(
                        user_id=nearby_user.id,
                        type=NotificationType.CRITICAL,
                        channel=NotificationChannel.IN_APP,
                        title="Emergency nearby",
                        message=f"Help requested near {_maps_url(round(lat, 3), round(lng, 3))}. Time: {datetime.utcnow().strftime('%H:%M UTC')}.",
                    ))
        await update_user_location(user_id, lat, lng)
        await db.commit()
        return {
            "sos_id": str(sos.id),
            "guardians_notified": len(guardians) if sos.guardians_notified else 0,
            "nearby_police": nearby_police,
            "community_notified": community_count,
            "location_link": _maps_url(lat, lng),
        }


async def list_sos_events(limit: int = 100) -> list[WomenSOS]:
    async with async_session() as db:
        result = await db.execute(select(WomenSOS).order_by(WomenSOS.created_at.desc()).limit(limit))
        return list(result.scalars().all())


async def get_nearby_sos_alerts(lat: float, lng: float, radius_km: float = 10.0) -> list[dict[str, Any]]:
    async with async_session() as db:
        result = await db.execute(select(WomenSOS).where(WomenSOS.status == "active"))
        alerts = []
        for sos in result.scalars().all():
            distance = _haversine_km(lat, lng, sos.lat, sos.lng)
            if distance <= radius_km:
                user = await db.get(User, sos.user_id)
                alerts.append({
                    "sos_id": str(sos.id),
                    "user_name": user.full_name if user else "Unknown",
                    "contact": user.phone if user else "",
                    "lat": sos.lat,
                    "lng": sos.lng,
                    "distance_km": round(distance, 2),
                    "status": sos.case_status,
                    "created_at": sos.created_at,
                    "description": sos.description,
                })
        return alerts


async def update_sos_case_status(sos_id: str, case_status: str) -> None:
    async with async_session() as db:
        sos = await db.get(WomenSOS, uuid.UUID(sos_id))
        if not sos:
            raise ValueError("SOS event not found")
        sos.case_status = case_status
        if case_status in {"resolved", "false_alarm"}:
            sos.status = "resolved" if case_status == "resolved" else "cancelled"
            sos.resolved_at = datetime.utcnow()
        await db.commit()


async def list_my_notifications(user_id: str, unread_only: bool = False, limit: int = 50) -> list[Notification]:
    async with async_session() as db:
        stmt = select(Notification).where(Notification.user_id == uuid.UUID(user_id)).order_by(Notification.created_at.desc()).limit(limit)
        if unread_only:
            stmt = stmt.where(Notification.is_read.is_(False))
        result = await db.execute(stmt)
        return list(result.scalars().all())

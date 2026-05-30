"""
SOS Engine - Handles emergency triggering, police/hospital discovery,
response time calculation, and guardian notification dispatch.
"""

import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, text
from app.models.emergency import SOSAlert, EmergencyContact, SOSStatus, EmergencyType
from app.models.safety import PoliceStation, Hospital
from app.models.guardian import GuardianCircle, GuardianMember, GuardianAlert, AlertType
from app.models.user import User
from app.services.safety_engine import SafetyEngine
from app.config import get_settings

settings = get_settings()


class SOSEngine:
    """Emergency response coordination engine."""

    # Response priority matrix based on emergency type
    PRIORITY_MAP = {
        "harassment": "critical",
        "crime": "critical",
        "accident": "critical",
        "medical": "critical",
        "fire": "critical",
        "natural_disaster": "high",
        "flood": "high",
        "general": "medium",
    }

    def __init__(self, db: AsyncSession):
        self.db = db
        self.safety_engine = SafetyEngine(db)

    async def trigger_sos(
        self,
        user: User,
        lat: float,
        lng: float,
        emergency_type: str = "general",
        description: Optional[str] = None,
        travel_direction: Optional[float] = None,
        speed_kmh: Optional[float] = None,
        current_route_id: Optional[uuid.UUID] = None,
        device_info: Optional[dict] = None,
    ) -> dict:
        """
        Process SOS trigger: create alert, find nearest responders,
        calculate ETAs, notify guardians, and return full response.
        """
        # 1. Create SOS alert record
        try:
            emergency_enum = EmergencyType(emergency_type)
        except ValueError:
            emergency_enum = EmergencyType.GENERAL

        sos_alert = SOSAlert(
            user_id=user.id,
            emergency_type=emergency_enum,
            status=SOSStatus.TRIGGERED,
            description=description,
            lat=lat,
            lng=lng,
            address=f"{lat:.4f}, {lng:.4f}",
            travel_direction=travel_direction,
            speed_kmh=speed_kmh,
            current_route_id=current_route_id,
            device_info=device_info,
            response_priority=self.PRIORITY_MAP.get(emergency_type, "medium"),
            triggered_at=datetime.utcnow(),
        )

        # 2. Find nearest police stations
        nearest_police = await self._find_nearest_services(
            PoliceStation, lat, lng, settings.POLICE_SEARCH_RADIUS_KM, limit=3
        )

        # 3. Find nearest hospitals
        nearest_hospitals = await self._find_nearest_services(
            Hospital, lat, lng, settings.HOSPITAL_SEARCH_RADIUS_KM, limit=3
        )

        # 4. Calculate ETAs
        police_eta = None
        hospital_eta = None
        nearest_police_data = None
        nearest_hospital_data = None

        if nearest_police:
            np = nearest_police[0]
            police_eta = self._estimate_eta(np["distance_km"])
            sos_alert.nearest_police_station_id = np["id"]
            sos_alert.police_eta_minutes = police_eta
            nearest_police_data = {
                "id": str(np["id"]),
                "name": np["name"],
                "lat": np["lat"],
                "lng": np["lng"],
                "phone": np["phone"],
                "distance_km": np["distance_km"],
                "eta_minutes": police_eta,
            }

        if nearest_hospitals:
            nh = nearest_hospitals[0]
            hospital_eta = self._estimate_eta(nh["distance_km"], speed_kmh=40)
            sos_alert.nearest_hospital_id = nh["id"]
            sos_alert.ambulance_eta_minutes = hospital_eta
            nearest_hospital_data = {
                "id": str(nh["id"]),
                "name": nh["name"],
                "lat": nh["lat"],
                "lng": nh["lng"],
                "phone": nh["phone"],
                "distance_km": nh["distance_km"],
                "eta_minutes": hospital_eta,
            }

        # 5. AI risk analysis
        risk_analysis = await self.safety_engine.calculate_safety_score(lat, lng)
        sos_alert.ai_risk_analysis = risk_analysis
        sos_alert.threat_level = 100 - risk_analysis["overall_score"]

        # 6. Save SOS alert
        self.db.add(sos_alert)
        await self.db.flush()

        # 7. Notify guardian circles
        guardian_alerts_sent = await self._notify_guardians(user, sos_alert)

        return {
            "id": sos_alert.id,
            "emergency_type": emergency_type,
            "status": sos_alert.status.value,
            "lat": lat,
            "lng": lng,
            "address": sos_alert.address,
            "nearest_police_station": nearest_police_data,
            "nearest_hospital": nearest_hospital_data,
            "police_eta_minutes": police_eta,
            "ambulance_eta_minutes": hospital_eta,
            "response_priority": sos_alert.response_priority,
            "ai_risk_analysis": risk_analysis,
            "threat_level": sos_alert.threat_level,
            "guardian_alerts_sent": guardian_alerts_sent,
            "triggered_at": sos_alert.triggered_at,
            "all_nearby_police": [
                {
                    "id": str(p["id"]), "name": p["name"],
                    "distance_km": p["distance_km"],
                    "eta_minutes": self._estimate_eta(p["distance_km"]),
                }
                for p in nearest_police
            ],
            "all_nearby_hospitals": [
                {
                    "id": str(h["id"]), "name": h["name"],
                    "distance_km": h["distance_km"],
                    "eta_minutes": self._estimate_eta(h["distance_km"], 40),
                }
                for h in nearest_hospitals
            ],
        }

    async def _find_nearest_services(
        self, model, lat: float, lng: float, radius_km: float, limit: int = 5
    ) -> list[dict]:
        """Find nearest police stations or hospitals within radius."""
        try:
            # Try PostGIS spatial query
            point = func.ST_SetSRID(func.ST_MakePoint(lng, lat), 4326)
            stmt = (
                select(
                    model.id,
                    model.name,
                    model.lat,
                    model.lng,
                    model.phone,
                    (func.ST_Distance(
                        func.cast(model.location, func.ST_Geography),
                        func.cast(point, func.ST_Geography),
                    ) / 1000).label("distance_km"),
                )
                .where(model.is_active == True)
                .order_by("distance_km")
                .limit(limit)
            )
            result = await self.db.execute(stmt)
            rows = result.all()
            return [
                {
                    "id": row.id,
                    "name": row.name,
                    "lat": row.lat,
                    "lng": row.lng,
                    "phone": row.phone,
                    "distance_km": round(row.distance_km, 2),
                }
                for row in rows
            ]
        except Exception:
            # Fallback: Haversine query
            return await self._find_nearest_haversine(model, lat, lng, radius_km, limit)

    async def _find_nearest_haversine(
        self, model, lat: float, lng: float, radius_km: float, limit: int
    ) -> list[dict]:
        """Fallback nearest-neighbor search using Haversine formula."""
        try:
            haversine_sql = text(f"""
                SELECT id, name, lat, lng, phone,
                    (6371 * acos(
                        cos(radians(:lat)) * cos(radians(lat)) *
                        cos(radians(lng) - radians(:lng)) +
                        sin(radians(:lat)) * sin(radians(lat))
                    )) AS distance_km
                FROM {model.__tablename__}
                WHERE is_active = true
                ORDER BY distance_km
                LIMIT :limit
            """)
            result = await self.db.execute(
                haversine_sql, {"lat": lat, "lng": lng, "limit": limit}
            )
            rows = result.all()
            return [
                {
                    "id": row.id,
                    "name": row.name,
                    "lat": row.lat,
                    "lng": row.lng,
                    "phone": row.phone,
                    "distance_km": round(row.distance_km, 2),
                }
                for row in rows
            ]
        except Exception:
            return []

    def _estimate_eta(self, distance_km: float, speed_kmh: float = 30) -> float:
        """Estimate arrival time in minutes based on distance and speed."""
        if distance_km <= 0:
            return 1.0
        eta = (distance_km / speed_kmh) * 60
        return round(max(eta, 1.0), 1)

    async def _notify_guardians(self, user: User, sos_alert: SOSAlert) -> int:
        """Send alerts to all guardian circle members."""
        alerts_sent = 0
        try:
            # Find all circles where user is owner
            stmt = select(GuardianCircle).where(
                GuardianCircle.owner_id == user.id,
                GuardianCircle.is_active == True,
            )
            result = await self.db.execute(stmt)
            circles = result.scalars().all()

            for circle in circles:
                alert = GuardianAlert(
                    circle_id=circle.id,
                    triggered_by=user.id,
                    alert_type=AlertType.SOS,
                    lat=sos_alert.lat,
                    lng=sos_alert.lng,
                    message=f"🚨 SOS Alert from {user.full_name}! "
                            f"Emergency: {sos_alert.emergency_type}. "
                            f"Location: {sos_alert.lat:.4f}, {sos_alert.lng:.4f}",
                    alert_metadata={
                        "sos_id": str(sos_alert.id),
                        "emergency_type": sos_alert.emergency_type.value,
                        "threat_level": sos_alert.threat_level,
                    },
                    sos_alert_id=sos_alert.id,
                )
                self.db.add(alert)
                alerts_sent += 1

            await self.db.flush()
        except Exception:
            pass
        return alerts_sent

    async def update_sos_status(
        self, sos_id: uuid.UUID, status: str, user: User
    ) -> Optional[SOSAlert]:
        """Update SOS alert status."""
        stmt = select(SOSAlert).where(SOSAlert.id == sos_id)
        result = await self.db.execute(stmt)
        alert = result.scalar_one_or_none()
        if alert:
            try:
                alert.status = SOSStatus(status)
            except ValueError:
                return None
            if alert.status == SOSStatus.RESOLVED:
                alert.resolved_at = datetime.utcnow()
            elif alert.status == SOSStatus.ACKNOWLEDGED:
                alert.acknowledged_at = datetime.utcnow()
            await self.db.flush()
        return alert

    async def get_user_sos_history(self, user_id: uuid.UUID, limit: int = 20) -> list:
        """Get SOS alert history for a user."""
        stmt = (
            select(SOSAlert)
            .where(SOSAlert.user_id == user_id)
            .order_by(SOSAlert.triggered_at.desc())
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

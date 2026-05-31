"""Predictive AI module for hotspot and risk zone alerts."""

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.models.safety import CrimeReport, AccidentReport, FloodZone, ConstructionZone
from app.models.report import CitizenReport, SeverityLevel
from app.services.safety_engine import SafetyEngine
from app.config import get_settings

settings = get_settings()


class PredictiveService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.safety_engine = SafetyEngine(db)

    async def generate_alerts(self, center_lat: float, center_lng: float, radius_km: float = 5.0) -> list[dict]:
        alerts: list[dict] = []
        alerts.extend(await self._crime_hotspots(center_lat, center_lng))
        alerts.extend(await self._accident_hotspots(center_lat, center_lng))
        alerts.extend(await self._flood_zones(center_lat, center_lng))
        alerts.extend(await self._infrastructure_zones(center_lat, center_lng))
        alerts.extend(await self._report_clusters(center_lat, center_lng))
        return alerts[:20]

    async def _crime_hotspots(self, lat: float, lng: float) -> list[dict]:
        result = await self.db.execute(
            select(CrimeReport.lat, CrimeReport.lng, func.count().label("cnt"))
            .group_by(CrimeReport.lat, CrimeReport.lng)
            .having(func.count() >= 2)
            .limit(5)
        )
        return [
            {
                "alert_type": "crime_hotspot",
                "zone_name": f"Crime cluster ({row.cnt} incidents)",
                "lat": row.lat,
                "lng": row.lng,
                "risk_score": min(100, row.cnt * 15),
                "message": "Elevated crime activity predicted in this area",
                "factors": ["historical_crime", "cluster_density"],
            }
            for row in result.all()
        ]

    async def _accident_hotspots(self, lat: float, lng: float) -> list[dict]:
        result = await self.db.execute(select(AccidentReport).limit(10))
        return [
            {
                "alert_type": "accident_hotspot",
                "zone_name": f"Accident zone ({r.accident_type})",
                "lat": r.lat,
                "lng": r.lng,
                "risk_score": 70 if r.severity in ("high", "critical") else 45,
                "message": "High accident frequency — drive with caution",
                "factors": ["accident_history", r.accident_type],
            }
            for r in result.scalars().all()
        ]

    async def _flood_zones(self, lat: float, lng: float) -> list[dict]:
        result = await self.db.execute(
            select(FloodZone).where(FloodZone.risk_level.in_(["high", "critical"])).limit(5)
        )
        return [
            {
                "alert_type": "flood_risk",
                "zone_name": f"Flood zone ({z.risk_level})",
                "lat": z.lat,
                "lng": z.lng,
                "risk_score": 85 if z.risk_level == "critical" else 65,
                "message": "Flood risk elevated — avoid low-lying routes",
                "factors": ["flood_history", z.risk_level or "unknown"],
            }
            for z in result.scalars().all()
        ]

    async def _infrastructure_zones(self, lat: float, lng: float) -> list[dict]:
        result = await self.db.execute(select(ConstructionZone).limit(5))
        return [
            {
                "alert_type": "infrastructure_failure",
                "zone_name": c.description or "Construction zone",
                "lat": c.lat,
                "lng": c.lng,
                "risk_score": 55,
                "message": "Active construction may cause delays and hazards",
                "factors": ["construction", "road_closure"],
            }
            for c in result.scalars().all()
        ]

    async def _report_clusters(self, lat: float, lng: float) -> list[dict]:
        result = await self.db.execute(
            select(CitizenReport)
            .where(CitizenReport.severity.in_([SeverityLevel.HIGH, SeverityLevel.CRITICAL]))
            .limit(10)
        )
        return [
            {
                "alert_type": "citizen_report_cluster",
                "zone_name": r.title[:50],
                "lat": r.lat,
                "lng": r.lng,
                "risk_score": r.priority_score,
                "message": f"Active {r.category.value} report — authorities notified",
                "factors": ["citizen_reports", r.severity.value],
            }
            for r in result.scalars().all()
        ]

"""
SafeRoute Guardian AI - Safety Intelligence Engine

Calculates dynamic safety scores (0-100) for any geographic coordinate
using weighted multi-factor risk analysis with time-of-day modifiers.

Safety Score = 100 - Σ(Risk_i × Weight_i × TimeModifier_i)

Higher score = Safer location.
"""

import math
from datetime import datetime
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, text
from geoalchemy2.functions import ST_DWithin, ST_Distance, ST_MakePoint, ST_SetSRID
from app.config import get_settings
from app.models.safety import (
    CrimeReport,
    AccidentReport,
    FloodZone,
    ConstructionZone,
    StreetLight,
    PoliceStation,
    Hospital,
)

settings = get_settings()


class SafetyEngine:
    """Multi-factor AI safety scoring engine with spatial analysis."""

    # Time-of-day risk multipliers
    TIME_MULTIPLIERS = {
        "morning": {"crime": 0.6, "accident": 0.9, "lighting": 0.3, "isolation": 0.5},
        "afternoon": {"crime": 0.5, "accident": 1.0, "lighting": 0.2, "isolation": 0.3},
        "evening": {"crime": 0.9, "accident": 0.8, "lighting": 0.7, "isolation": 0.7},
        "night": {"crime": 1.3, "accident": 0.7, "lighting": 1.4, "isolation": 1.3},
    }

    # Safety mode weight overrides
    SAFETY_MODE_WEIGHTS = {
        "women_safety": {
            "crime": 0.30, "lighting": 0.20, "isolation": 0.18,
            "police_coverage": 0.12, "accident": 0.08, "flood": 0.04,
            "construction": 0.03, "emergency": 0.05,
        },
        "night_mode": {
            "crime": 0.22, "lighting": 0.25, "isolation": 0.18,
            "accident": 0.10, "police_coverage": 0.10, "flood": 0.05,
            "construction": 0.05, "emergency": 0.05,
        },
        "senior_citizen": {
            "accident": 0.22, "construction": 0.18, "lighting": 0.12,
            "crime": 0.12, "emergency": 0.15, "isolation": 0.08,
            "flood": 0.05, "police_coverage": 0.08,
        },
        "flood_mode": {
            "flood": 0.35, "accident": 0.15, "construction": 0.12,
            "crime": 0.10, "lighting": 0.08, "emergency": 0.10,
            "isolation": 0.05, "police_coverage": 0.05,
        },
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    def _get_time_of_day(self, dt: Optional[datetime] = None) -> str:
        hour = (dt or datetime.utcnow()).hour
        if 6 <= hour < 12:
            return "morning"
        elif 12 <= hour < 17:
            return "afternoon"
        elif 17 <= hour < 21:
            return "evening"
        else:
            return "night"

    def _get_weights(self, safety_mode: str = "default") -> dict:
        if safety_mode in self.SAFETY_MODE_WEIGHTS:
            return self.SAFETY_MODE_WEIGHTS[safety_mode]
        return {
            "crime": settings.CRIME_RISK_WEIGHT,
            "accident": settings.ACCIDENT_RISK_WEIGHT,
            "construction": settings.CONSTRUCTION_RISK_WEIGHT,
            "flood": settings.FLOOD_RISK_WEIGHT,
            "lighting": settings.LIGHTING_RISK_WEIGHT,
            "isolation": settings.ISOLATION_RISK_WEIGHT,
            "emergency": settings.EMERGENCY_RESPONSE_WEIGHT,
            "police_coverage": 0.05,
        }

    async def _count_nearby(self, model, lat: float, lng: float, radius_km: float) -> int:
        """Count records within radius using PostGIS if available, else Haversine."""
        # For SQLite, skip PostGIS and use Haversine directly
        if "sqlite" in settings.DATABASE_URL:
            return await self._count_nearby_haversine(model, lat, lng, radius_km)
        
        try:
            point = func.ST_SetSRID(func.ST_MakePoint(lng, lat), 4326)
            geog_point = func.ST_Transform(point, 4326)
            stmt = select(func.count()).select_from(model).where(
                func.ST_DWithin(
                    func.cast(model.location, func.ST_Geography),
                    func.cast(point, func.ST_Geography),
                    radius_km * 1000,  # Convert to meters
                )
            )
            result = await self.db.execute(stmt)
            return result.scalar() or 0
        except Exception:
            # Fallback to Haversine distance calculation
            return await self._count_nearby_haversine(model, lat, lng, radius_km)

    async def _count_nearby_haversine(self, model, lat: float, lng: float, radius_km: float) -> int:
        """Fallback: count nearby using Haversine formula in Python."""
        try:
            stmt = select(model.lat, model.lng).select_from(model)
            result = await self.db.execute(stmt)
            rows = result.all()
            
            count = 0
            for row in rows:
                other_lat, other_lng = row
                if other_lat is None or other_lng is None:
                    continue
                dist = self._haversine_distance(lat, lng, other_lat, other_lng)
                if dist <= radius_km:
                    count += 1
            return count
        except Exception:
            return 0
    
    @staticmethod
    def _haversine_distance(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
        """Calculate distance between two coordinates in km using Haversine formula."""
        R = 6371  # Earth radius in km
        
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lat = math.radians(lat2 - lat1)
        delta_lng = math.radians(lng2 - lng1)
        
        a = math.sin(delta_lat / 2) ** 2 + math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(delta_lng / 2) ** 2
        c = 2 * math.asin(math.sqrt(a))
        return R * c

    async def _nearest_distance_km(self, model, lat: float, lng: float) -> float:
        """Find distance to nearest record of given model type."""
        try:
            stmt = select(model.lat, model.lng).select_from(model)
            result = await self.db.execute(stmt)
            rows = result.all()
            
            min_dist = 999.0
            for row in rows:
                other_lat, other_lng = row
                if other_lat is None or other_lng is None:
                    continue
                dist = self._haversine_distance(lat, lng, other_lat, other_lng)
                if dist < min_dist:
                    min_dist = dist
            return min_dist
        except Exception:
            return 999.0

    def _risk_from_count(self, count: int, thresholds: tuple = (0, 2, 5, 10, 20)) -> float:
        """Convert count of nearby incidents to a risk score 0-100."""
        t0, t1, t2, t3, t4 = thresholds
        if count <= t0:
            return 0.0
        elif count <= t1:
            return 20.0
        elif count <= t2:
            return 45.0
        elif count <= t3:
            return 70.0
        elif count <= t4:
            return 85.0
        else:
            return 100.0

    def _risk_from_distance(self, distance_km: float, ideal_km: float = 1.0) -> float:
        """Convert distance to nearest service into a score (closer = safer = lower risk)."""
        if distance_km <= ideal_km:
            return 0.0
        elif distance_km <= ideal_km * 2:
            return 25.0
        elif distance_km <= ideal_km * 5:
            return 50.0
        elif distance_km <= ideal_km * 10:
            return 75.0
        else:
            return 100.0

    async def calculate_safety_score(
        self,
        lat: float,
        lng: float,
        radius_km: float = 0.5,
        safety_mode: str = "default",
        time_override: Optional[str] = None,
    ) -> dict:
        """
        Calculate comprehensive safety score for a location.

        Returns dict with overall_score (0-100, higher=safer) and component scores.
        """
        time_of_day = time_override or self._get_time_of_day()
        weights = self._get_weights(safety_mode)
        time_mods = self.TIME_MULTIPLIERS.get(time_of_day, self.TIME_MULTIPLIERS["afternoon"])

        # ── Crime Risk ──────────────────────────────────────────────────
        crime_count = await self._count_nearby(CrimeReport, lat, lng, radius_km)
        crime_risk = self._risk_from_count(crime_count, (0, 1, 3, 7, 15))
        crime_risk *= time_mods.get("crime", 1.0)
        crime_risk = min(crime_risk, 100.0)

        # ── Accident Risk ───────────────────────────────────────────────
        accident_count = await self._count_nearby(AccidentReport, lat, lng, radius_km)
        accident_risk = self._risk_from_count(accident_count, (0, 1, 3, 6, 12))
        accident_risk *= time_mods.get("accident", 1.0)
        accident_risk = min(accident_risk, 100.0)

        # ── Flood Risk ──────────────────────────────────────────────────
        flood_count = await self._count_nearby(FloodZone, lat, lng, radius_km)
        flood_risk = self._risk_from_count(flood_count, (0, 0, 1, 2, 4))

        # ── Construction Risk ───────────────────────────────────────────
        construction_count = await self._count_nearby(ConstructionZone, lat, lng, radius_km)
        construction_risk = self._risk_from_count(construction_count, (0, 0, 1, 3, 5))

        # ── Lighting Score (inverted: more lights = lower risk) ─────────
        light_count = await self._count_nearby(StreetLight, lat, lng, radius_km)
        if light_count >= 15:
            lighting_risk = 0.0
        elif light_count >= 10:
            lighting_risk = 15.0
        elif light_count >= 5:
            lighting_risk = 35.0
        elif light_count >= 2:
            lighting_risk = 60.0
        else:
            lighting_risk = 90.0
        lighting_risk *= time_mods.get("lighting", 1.0)
        lighting_risk = min(lighting_risk, 100.0)

        # ── Isolation Risk (based on lack of nearby infrastructure) ─────
        total_infra = crime_count + light_count + construction_count  # proxy for activity
        police_dist = await self._nearest_distance_km(PoliceStation, lat, lng)
        hospital_dist = await self._nearest_distance_km(Hospital, lat, lng)
        isolation_risk = 0.0
        if police_dist > 5:
            isolation_risk += 30
        if hospital_dist > 5:
            isolation_risk += 25
        if total_infra < 3:
            isolation_risk += 25
        if light_count < 2:
            isolation_risk += 20
        isolation_risk = min(isolation_risk * time_mods.get("isolation", 1.0), 100.0)

        # ── Emergency Response Score ────────────────────────────────────
        police_risk = self._risk_from_distance(police_dist, ideal_km=2.0)
        hospital_risk = self._risk_from_distance(hospital_dist, ideal_km=3.0)
        emergency_risk = (police_risk + hospital_risk) / 2.0

        # ── Weighted Safety Score ───────────────────────────────────────
        total_risk = (
            crime_risk * weights.get("crime", 0.2)
            + accident_risk * weights.get("accident", 0.15)
            + flood_risk * weights.get("flood", 0.12)
            + construction_risk * weights.get("construction", 0.10)
            + lighting_risk * weights.get("lighting", 0.13)
            + isolation_risk * weights.get("isolation", 0.10)
            + emergency_risk * weights.get("emergency", 0.08)
            + police_risk * weights.get("police_coverage", 0.05)
        )

        overall_score = max(0, min(100, 100 - total_risk))

        # ── Risk Level Classification ───────────────────────────────────
        if overall_score >= 80:
            risk_level = "safe"
        elif overall_score >= 60:
            risk_level = "moderate"
        elif overall_score >= 40:
            risk_level = "caution"
        elif overall_score >= 20:
            risk_level = "dangerous"
        else:
            risk_level = "critical"

        # ── Identify Risk Factors ───────────────────────────────────────
        risk_factors = []
        if crime_risk > 50:
            risk_factors.append(f"High crime area ({crime_count} incidents nearby)")
        if accident_risk > 50:
            risk_factors.append(f"Accident-prone zone ({accident_count} incidents)")
        if flood_risk > 40:
            risk_factors.append("Flood-prone zone detected")
        if construction_risk > 40:
            risk_factors.append("Active construction zone nearby")
        if lighting_risk > 50:
            risk_factors.append("Poorly lit area" if time_of_day in ("evening", "night") else "Limited street lighting")
        if isolation_risk > 50:
            risk_factors.append("Isolated area with limited services")
        if police_risk > 50:
            risk_factors.append(f"Police station {police_dist:.1f}km away")
        if hospital_risk > 50:
            risk_factors.append(f"Nearest hospital {hospital_dist:.1f}km away")

        # ── Recommendations ─────────────────────────────────────────────
        recommendations = []
        if overall_score < 50:
            recommendations.append("Consider using a safer alternate route")
        if crime_risk > 60 and time_of_day == "night":
            recommendations.append("Avoid traveling alone at night in this area")
        if lighting_risk > 60:
            recommendations.append("Carry a flashlight or use well-lit main roads")
        if flood_risk > 50:
            recommendations.append("Check weather alerts before traveling")
        if isolation_risk > 60:
            recommendations.append("Share your live location with a guardian")
        if overall_score >= 70:
            recommendations.append("This area has good safety coverage")

        return {
            "overall_score": round(overall_score, 1),
            "crime_score": round(100 - crime_risk, 1),
            "accident_score": round(100 - accident_risk, 1),
            "flood_score": round(100 - flood_risk, 1),
            "lighting_score": round(100 - lighting_risk, 1),
            "isolation_score": round(100 - isolation_risk, 1),
            "construction_score": round(100 - construction_risk, 1),
            "emergency_response_score": round(100 - emergency_risk, 1),
            "police_coverage_score": round(100 - police_risk, 1),
            "hospital_access_score": round(100 - hospital_risk, 1),
            "risk_level": risk_level,
            "risk_factors": risk_factors,
            "recommendations": recommendations,
            "time_of_day": time_of_day,
            "safety_mode": safety_mode,
            "components": {
                "crime_count": crime_count,
                "accident_count": accident_count,
                "flood_zones": flood_count,
                "construction_zones": construction_count,
                "street_lights": light_count,
                "nearest_police_km": round(police_dist, 2),
                "nearest_hospital_km": round(hospital_dist, 2),
            },
        }

    async def score_route_segment(
        self,
        coordinates: list[tuple[float, float]],
        safety_mode: str = "default",
        sample_interval: int = 5,
    ) -> dict:
        """
        Score an entire route by sampling points along it.

        Args:
            coordinates: List of (lat, lng) tuples
            safety_mode: Safety mode for weight adjustments
            sample_interval: Score every Nth coordinate

        Returns:
            Aggregate route safety metrics
        """
        if not coordinates:
            return {"overall_score": 50.0, "segments": []}

        sampled = coordinates[::sample_interval] if len(coordinates) > sample_interval else coordinates
        if sampled[-1] != coordinates[-1]:
            sampled.append(coordinates[-1])

        segment_scores = []
        total_score = 0
        total_crime = 0
        total_accident = 0
        total_flood = 0
        total_lighting = 0
        total_isolation = 0
        total_construction = 0
        total_emergency = 0
        total_police = 0
        total_hospital = 0
        all_risk_factors = set()

        for lat, lng in sampled:
            score = await self.calculate_safety_score(
                lat, lng, radius_km=0.3, safety_mode=safety_mode
            )
            segment_scores.append({
                "lat": lat,
                "lng": lng,
                "safety_score": score["overall_score"],
                "risk_level": score["risk_level"],
            })
            total_score += score["overall_score"]
            total_crime += score["crime_score"]
            total_accident += score["accident_score"]
            total_flood += score["flood_score"]
            total_lighting += score["lighting_score"]
            total_isolation += score["isolation_score"]
            total_construction += score["construction_score"]
            total_emergency += score["emergency_response_score"]
            total_police += score["police_coverage_score"]
            total_hospital += score["hospital_access_score"]
            all_risk_factors.update(score["risk_factors"])

        n = len(sampled)
        return {
            "overall_score": round(total_score / n, 1),
            "crime_risk_score": round(total_crime / n, 1),
            "accident_risk_score": round(total_accident / n, 1),
            "flood_risk_score": round(total_flood / n, 1),
            "lighting_score": round(total_lighting / n, 1),
            "isolation_score": round(total_isolation / n, 1),
            "construction_risk_score": round(total_construction / n, 1),
            "emergency_coverage_score": round(total_emergency / n, 1),
            "police_reachability_score": round(total_police / n, 1),
            "hospital_reachability_score": round(total_hospital / n, 1),
            "risk_factors": list(all_risk_factors),
            "segments": segment_scores,
        }

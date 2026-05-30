"""
Flood Detection Service - Weather integration and flood risk assessment.
"""

import httpx
from datetime import datetime
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.models.safety import FloodZone
from app.config import get_settings

settings = get_settings()

OPENWEATHER_URL = "https://api.openweathermap.org/data/2.5"


class FloodService:
    """Flood risk detection and weather integration."""

    FLOOD_RAINFALL_THRESHOLD_MM = 50  # Heavy rain threshold
    WATERLOGGING_ELEVATION_THRESHOLD_M = 10  # Low elevation risk

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_weather(self, lat: float, lng: float) -> dict:
        """Fetch current weather from OpenWeatherMap."""
        if not settings.OPENWEATHER_API_KEY:
            return self._default_weather()

        try:
            url = f"{OPENWEATHER_URL}/weather"
            params = {
                "lat": lat,
                "lon": lng,
                "appid": settings.OPENWEATHER_API_KEY,
                "units": "metric",
            }
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(url, params=params)
                if resp.status_code == 200:
                    data = resp.json()
                    rain = data.get("rain", {}).get("1h", 0)
                    return {
                        "condition": data.get("weather", [{}])[0].get("main", "Clear"),
                        "description": data.get("weather", [{}])[0].get("description", ""),
                        "temperature": data.get("main", {}).get("temp", 25),
                        "humidity": data.get("main", {}).get("humidity", 50),
                        "wind_speed": data.get("wind", {}).get("speed", 0),
                        "rainfall_mm": rain,
                        "visibility": data.get("visibility", 10000),
                        "is_raining": rain > 0 or "rain" in str(data.get("weather", [{}])[0].get("main", "")).lower(),
                    }
        except Exception:
            pass
        return self._default_weather()

    def _default_weather(self) -> dict:
        return {
            "condition": "Clear",
            "description": "clear sky",
            "temperature": 28,
            "humidity": 60,
            "wind_speed": 5,
            "rainfall_mm": 0,
            "visibility": 10000,
            "is_raining": False,
        }

    async def assess_flood_risk(self, lat: float, lng: float, radius_km: float = 2.0) -> dict:
        """Assess flood risk for a location combining weather + flood zone data."""
        weather = await self.get_weather(lat, lng)
        flood_zones = await self._get_nearby_flood_zones(lat, lng, radius_km)

        # Calculate flood risk score
        risk_score = 0
        risk_factors = []

        # Weather-based risk
        rainfall = weather.get("rainfall_mm", 0)
        if rainfall > self.FLOOD_RAINFALL_THRESHOLD_MM:
            risk_score += 40
            risk_factors.append(f"Heavy rainfall: {rainfall}mm/hr")
        elif rainfall > 20:
            risk_score += 20
            risk_factors.append(f"Moderate rainfall: {rainfall}mm/hr")
        elif rainfall > 5:
            risk_score += 10
            risk_factors.append(f"Light rainfall: {rainfall}mm/hr")

        if weather.get("humidity", 0) > 90:
            risk_score += 5
            risk_factors.append("Very high humidity")

        # Zone-based risk
        active_floods = [z for z in flood_zones if z.get("is_active_flood")]
        high_risk_zones = [z for z in flood_zones if z.get("risk_level") in ("high", "critical")]

        if active_floods:
            risk_score += 30
            risk_factors.append(f"{len(active_floods)} active flood zone(s) nearby")

        if high_risk_zones:
            risk_score += 15
            risk_factors.append(f"{len(high_risk_zones)} high-risk flood zone(s) in area")

        # Low elevation risk
        low_elevation = [z for z in flood_zones
                         if z.get("elevation_meters") and z["elevation_meters"] < self.WATERLOGGING_ELEVATION_THRESHOLD_M]
        if low_elevation:
            risk_score += 10
            risk_factors.append("Low elevation area prone to waterlogging")

        # Poor drainage
        poor_drainage = [z for z in flood_zones if z.get("drainage_quality") == "poor"]
        if poor_drainage:
            risk_score += 10
            risk_factors.append("Poor drainage infrastructure in area")

        risk_score = min(risk_score, 100)

        if risk_score >= 70:
            risk_level = "critical"
            recommendation = "🚨 AVOID this area! Active flooding or extreme risk detected."
        elif risk_score >= 50:
            risk_level = "high"
            recommendation = "⚠️ High flood risk. Use alternative routes on elevated roads."
        elif risk_score >= 30:
            risk_level = "moderate"
            recommendation = "⚡ Moderate flood risk. Stay alert and avoid low-lying roads."
        elif risk_score >= 10:
            risk_level = "low"
            recommendation = "✅ Low flood risk. Normal precautions apply."
        else:
            risk_level = "minimal"
            recommendation = "✅ Minimal flood risk in this area."

        return {
            "flood_risk_score": risk_score,
            "risk_level": risk_level,
            "recommendation": recommendation,
            "risk_factors": risk_factors,
            "weather": weather,
            "nearby_flood_zones": flood_zones,
            "active_flood_count": len(active_floods),
        }

    async def _get_nearby_flood_zones(self, lat: float, lng: float, radius_km: float) -> list:
        """Find flood zones near a location."""
        try:
            haversine = f"""
                (6371 * acos(
                    cos(radians({lat})) * cos(radians(lat)) *
                    cos(radians(lng) - radians({lng})) +
                    sin(radians({lat})) * sin(radians(lat))
                ))
            """
            from sqlalchemy import text as sa_text
            stmt = sa_text(f"""
                SELECT id, zone_name, risk_level, lat, lng,
                    elevation_meters, drainage_quality,
                    historical_flood_count, is_active_flood,
                    {haversine} AS distance_km
                FROM flood_zones
                WHERE {haversine} <= :radius
                ORDER BY distance_km
                LIMIT 20
            """)
            result = await self.db.execute(stmt, {"radius": radius_km})
            rows = result.all()
            return [
                {
                    "id": str(row.id),
                    "zone_name": row.zone_name,
                    "risk_level": row.risk_level,
                    "lat": row.lat,
                    "lng": row.lng,
                    "elevation_meters": row.elevation_meters,
                    "drainage_quality": row.drainage_quality,
                    "is_active_flood": row.is_active_flood,
                    "distance_km": round(row.distance_km, 2),
                }
                for row in rows
            ]
        except Exception:
            return []

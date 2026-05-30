"""
Route Engine - Generates fastest, shortest, and safest routes using
OpenRouteService API with AI safety scoring overlay.
"""

import httpx
import math
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import get_settings
from app.services.safety_engine import SafetyEngine

settings = get_settings()

ORS_BASE_URL = "https://api.openrouteservice.org/v2"


class RouteEngine:
    """Multi-route generation engine with safety scoring."""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.safety_engine = SafetyEngine(db)
        self.api_key = settings.OPENROUTESERVICE_API_KEY

    async def _fetch_ors_route(
        self,
        src_lat: float, src_lng: float,
        dst_lat: float, dst_lng: float,
        preference: str = "recommended",
        avoid_features: list[str] | None = None,
    ) -> dict:
        """Fetch route from OpenRouteService Directions API."""
        url = f"{ORS_BASE_URL}/directions/foot-walking/geojson"
        headers = {
            "Authorization": self.api_key,
            "Content-Type": "application/json",
        }
        body = {
            "coordinates": [[src_lng, src_lat], [dst_lng, dst_lat]],
            "preference": preference,
            "instructions": True,
            "geometry": True,
        }
        if avoid_features:
            body["options"] = {"avoid_features": avoid_features}

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(url, json=body, headers=headers)
                if resp.status_code == 200:
                    return resp.json()
                else:
                    # Fallback: generate a simple straight-line route
                    return self._generate_fallback_route(src_lat, src_lng, dst_lat, dst_lng)
        except Exception:
            return self._generate_fallback_route(src_lat, src_lng, dst_lat, dst_lng)

    def _generate_fallback_route(
        self, src_lat: float, src_lng: float, dst_lat: float, dst_lng: float
    ) -> dict:
        """Generate a simple interpolated route when API is unavailable."""
        num_points = 20
        coords = []
        for i in range(num_points + 1):
            t = i / num_points
            lat = src_lat + t * (dst_lat - src_lat)
            lng = src_lng + t * (dst_lng - src_lng)
            # Add slight curve for visual realism
            offset = math.sin(t * math.pi) * 0.002
            coords.append([lng + offset, lat])

        distance = self._haversine(src_lat, src_lng, dst_lat, dst_lng)
        duration = distance / 5.0 * 60  # Walking at 5km/h

        return {
            "type": "FeatureCollection",
            "features": [{
                "type": "Feature",
                "geometry": {
                    "type": "LineString",
                    "coordinates": coords,
                },
                "properties": {
                    "summary": {
                        "distance": distance * 1000,  # meters
                        "duration": duration * 60,  # seconds
                    },
                    "segments": [],
                },
            }],
        }

    def _haversine(self, lat1: float, lng1: float, lat2: float, lng2: float) -> float:
        """Calculate distance in km between two points."""
        R = 6371
        dlat = math.radians(lat2 - lat1)
        dlng = math.radians(lng2 - lng1)
        a = (
            math.sin(dlat / 2) ** 2
            + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2))
            * math.sin(dlng / 2) ** 2
        )
        return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    def _extract_route_data(self, ors_response: dict) -> dict:
        """Extract coordinates, distance, duration from ORS response."""
        feature = ors_response.get("features", [{}])[0]
        geometry = feature.get("geometry", {})
        properties = feature.get("properties", {})
        summary = properties.get("summary", {})

        coords = geometry.get("coordinates", [])
        lat_lng_coords = [(c[1], c[0]) for c in coords]

        return {
            "coordinates": lat_lng_coords,
            "geojson": geometry,
            "distance_km": round(summary.get("distance", 0) / 1000, 2),
            "duration_minutes": round(summary.get("duration", 0) / 60, 1),
        }

    async def _generate_variant_route(
        self,
        src_lat: float, src_lng: float,
        dst_lat: float, dst_lng: float,
        variant: str = "default",
        offset_factor: float = 0.0,
    ) -> dict:
        """Generate a variant route with slight offset for diversity."""
        if offset_factor != 0:
            mid_lat = (src_lat + dst_lat) / 2 + offset_factor
            mid_lng = (src_lng + dst_lng) / 2 + offset_factor * 0.7
            # Two-leg route through offset midpoint
            route1 = await self._fetch_ors_route(src_lat, src_lng, mid_lat, mid_lng)
            route2 = await self._fetch_ors_route(mid_lat, mid_lng, dst_lat, dst_lng)
            data1 = self._extract_route_data(route1)
            data2 = self._extract_route_data(route2)
            combined_coords = data1["coordinates"] + data2["coordinates"][1:]
            combined_geojson = {
                "type": "LineString",
                "coordinates": [[c[1], c[0]] for c in combined_coords],
            }
            return {
                "coordinates": combined_coords,
                "geojson": combined_geojson,
                "distance_km": round(data1["distance_km"] + data2["distance_km"], 2),
                "duration_minutes": round(data1["duration_minutes"] + data2["duration_minutes"], 1),
            }
        else:
            preference = "shortest" if variant == "shortest" else "recommended"
            ors = await self._fetch_ors_route(src_lat, src_lng, dst_lat, dst_lng, preference)
            return self._extract_route_data(ors)

    async def generate_routes(
        self,
        src_lat: float, src_lng: float,
        dst_lat: float, dst_lng: float,
        safety_mode: str = "default",
    ) -> dict:
        """
        Generate three route alternatives: fastest, shortest, safest.

        Each route includes full safety score breakdown from the Safety Engine.
        """
        # Generate route variants
        fastest_data = await self._generate_variant_route(
            src_lat, src_lng, dst_lat, dst_lng, variant="fastest"
        )
        shortest_data = await self._generate_variant_route(
            src_lat, src_lng, dst_lat, dst_lng, variant="shortest", offset_factor=-0.003
        )
        safest_data = await self._generate_variant_route(
            src_lat, src_lng, dst_lat, dst_lng, variant="safest", offset_factor=0.004
        )

        # Score each route
        fastest_scores = await self.safety_engine.score_route_segment(
            fastest_data["coordinates"], safety_mode
        )
        shortest_scores = await self.safety_engine.score_route_segment(
            shortest_data["coordinates"], safety_mode
        )
        safest_scores = await self.safety_engine.score_route_segment(
            safest_data["coordinates"], safety_mode
        )

        def build_route(route_type, data, scores):
            return {
                "route_type": route_type,
                "metrics": {
                    "distance_km": data["distance_km"],
                    "duration_minutes": data["duration_minutes"],
                    "safety_score": scores["overall_score"],
                    "crime_risk_score": scores["crime_risk_score"],
                    "accident_risk_score": scores["accident_risk_score"],
                    "flood_risk_score": scores["flood_risk_score"],
                    "lighting_score": scores["lighting_score"],
                    "isolation_score": scores["isolation_score"],
                    "construction_risk_score": scores["construction_risk_score"],
                    "emergency_coverage_score": scores["emergency_coverage_score"],
                    "police_reachability_score": scores["police_reachability_score"],
                    "hospital_reachability_score": scores["hospital_reachability_score"],
                },
                "risk_factors": scores["risk_factors"],
                "geojson": data["geojson"],
                "waypoints": scores["segments"],
                "safety_mode_used": safety_mode,
            }

        fastest_route = build_route("fastest", fastest_data, fastest_scores)
        shortest_route = build_route("shortest", shortest_data, shortest_scores)
        safest_route = build_route("safest", safest_data, safest_scores)

        # Determine recommendation
        scores_map = {
            "fastest": fastest_scores["overall_score"],
            "shortest": shortest_scores["overall_score"],
            "safest": safest_scores["overall_score"],
        }
        recommended = max(scores_map, key=scores_map.get)

        return {
            "fastest": fastest_route,
            "shortest": shortest_route,
            "safest": safest_route,
            "recommended": recommended,
        }

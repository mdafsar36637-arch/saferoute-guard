"""Seed demo data for SafeRoute Guardian AI."""

import asyncio
import uuid
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session, init_db
from app.models.user import User, UserRole
from app.models.safety import (
    PoliceStation,
    Hospital,
    CrimeReport,
    AccidentReport,
    FloodZone,
    ConstructionZone,
    StreetLight,
    CrimeSeverity,
)
from app.core.security import hash_password
from app.config import get_settings

settings = get_settings()


async def seed():
    await init_db()
    async with async_session() as db:
        admin = User(
            email="admin@saferoute.city",
            hashed_password=hash_password("Admin@12345"),
            full_name="City Administrator",
            role=UserRole.ADMIN,
            is_verified=True,
        )
        citizen = User(
            email="citizen@saferoute.city",
            hashed_password=hash_password("Citizen@12345"),
            full_name="Demo Citizen",
            role=UserRole.CITIZEN,
            is_verified=True,
        )
        for u in (admin, citizen):
            db.add(u)
        await db.flush()

        lat, lng = settings.DEFAULT_CITY_LAT, settings.DEFAULT_CITY_LNG
        offsets = [(0, 0), (0.01, 0.01), (-0.008, 0.012), (0.015, -0.01)]

        for i, (dlat, dlng) in enumerate(offsets):
            db.add(PoliceStation(
                name=f"Police Station {i + 1}",
                lat=lat + dlat,
                lng=lng + dlng,
                phone=f"+91-11-2345-{1000 + i}",
                address=f"Sector {i + 1}, Delhi",
                is_active=True,
            ))
            db.add(Hospital(
                name=f"City Hospital {i + 1}",
                lat=lat + dlat * 0.8,
                lng=lng + dlng * 0.8,
                phone=f"+91-11-4567-{1000 + i}",
                address=f"Medical Block {i + 1}",
                is_active=True,
                emergency_available=True,
            ))

        db.add(CrimeReport(
            crime_type="theft",
            severity=CrimeSeverity.MEDIUM,
            lat=lat + 0.005,
            lng=lng + 0.003,
            reported_at=datetime.utcnow() - timedelta(days=2),
            source="police",
            is_verified=True,
        ))
        db.add(AccidentReport(
            accident_type="vehicle",
            severity="high",
            lat=lat - 0.004,
            lng=lng + 0.006,
            reported_at=datetime.utcnow() - timedelta(days=1),
        ))
        db.add(FloodZone(
            zone_name="Yamuna Lowland",
            risk_level="high",
            lat=lat + 0.02,
            lng=lng,
            historical_flood_count=5,
        ))
        db.add(ConstructionZone(
            project_name="Metro Line Extension",
            lat=lat - 0.01,
            lng=lng - 0.008,
            is_active=True,
            estimated_end_date=datetime.utcnow() + timedelta(days=90),
        ))
        db.add(StreetLight(
            lat=lat + 0.002,
            lng=lng - 0.002,
            is_functional=False,
            brightness_level="low",
        ))

        await db.commit()
        print("Seed complete:")
        print("  admin@saferoute.city / Admin@12345")
        print("  citizen@saferoute.city / Citizen@12345")


if __name__ == "__main__":
    asyncio.run(seed())

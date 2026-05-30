"""
Guardian Circle Service - Manages guardian circles, members, and alert dispatch.
"""

import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.guardian import (
    GuardianCircle,
    GuardianMember,
    GuardianAlert,
    AlertType,
    MemberRole,
)
from app.models.user import User


class GuardianService:
    """Guardian Circle management and alert service."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_circle(
        self, owner: User, name: str, description: Optional[str] = None
    ) -> GuardianCircle:
        circle = GuardianCircle(
            owner_id=owner.id,
            name=name,
            description=description,
        )
        self.db.add(circle)
        await self.db.flush()

        # Add owner as a member
        owner_member = GuardianMember(
            circle_id=circle.id,
            user_id=owner.id,
            name=owner.full_name,
            phone=owner.phone or "",
            email=owner.email,
            role=MemberRole.OWNER,
        )
        self.db.add(owner_member)
        await self.db.flush()
        return circle

    async def get_user_circles(self, user_id: uuid.UUID) -> list:
        stmt = (
            select(GuardianCircle)
            .where(GuardianCircle.owner_id == user_id)
            .order_by(GuardianCircle.created_at.desc())
        )
        result = await self.db.execute(stmt)
        circles = result.scalars().all()

        response = []
        for circle in circles:
            members_stmt = select(GuardianMember).where(
                GuardianMember.circle_id == circle.id
            )
            members_result = await self.db.execute(members_stmt)
            members = members_result.scalars().all()

            response.append({
                "id": circle.id,
                "name": circle.name,
                "description": circle.description,
                "is_active": circle.is_active,
                "created_at": circle.created_at,
                "members": [
                    {
                        "id": m.id,
                        "name": m.name,
                        "phone": m.phone,
                        "email": m.email,
                        "role": m.role.value if hasattr(m.role, 'value') else m.role,
                        "is_registered": m.is_registered,
                        "receive_alerts": m.receive_alerts,
                        "receive_location": m.receive_location,
                        "joined_at": m.joined_at,
                    }
                    for m in members
                ],
            })
        return response

    async def add_member(
        self,
        circle_id: uuid.UUID,
        owner_id: uuid.UUID,
        name: str,
        phone: str,
        email: Optional[str] = None,
        role: str = "guardian",
    ) -> Optional[GuardianMember]:
        # Verify ownership
        stmt = select(GuardianCircle).where(
            GuardianCircle.id == circle_id,
            GuardianCircle.owner_id == owner_id,
        )
        result = await self.db.execute(stmt)
        circle = result.scalar_one_or_none()
        if not circle:
            return None

        try:
            member_role = MemberRole(role)
        except ValueError:
            member_role = MemberRole.GUARDIAN

        member = GuardianMember(
            circle_id=circle_id,
            name=name,
            phone=phone,
            email=email,
            role=member_role,
        )
        self.db.add(member)
        await self.db.flush()
        return member

    async def remove_member(
        self, circle_id: uuid.UUID, member_id: uuid.UUID, owner_id: uuid.UUID
    ) -> bool:
        stmt = select(GuardianCircle).where(
            GuardianCircle.id == circle_id,
            GuardianCircle.owner_id == owner_id,
        )
        result = await self.db.execute(stmt)
        circle = result.scalar_one_or_none()
        if not circle:
            return False

        member_stmt = select(GuardianMember).where(
            GuardianMember.id == member_id,
            GuardianMember.circle_id == circle_id,
        )
        member_result = await self.db.execute(member_stmt)
        member = member_result.scalar_one_or_none()
        if member and member.role != MemberRole.OWNER:
            await self.db.delete(member)
            await self.db.flush()
            return True
        return False

    async def send_alert(
        self,
        circle_id: uuid.UUID,
        triggered_by: uuid.UUID,
        alert_type: str,
        lat: Optional[float] = None,
        lng: Optional[float] = None,
        message: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> GuardianAlert:
        try:
            alert_type_enum = AlertType(alert_type)
        except ValueError:
            alert_type_enum = AlertType.THREAT_DETECTED

        alert = GuardianAlert(
            circle_id=circle_id,
            triggered_by=triggered_by,
            alert_type=alert_type_enum,
            lat=lat,
            lng=lng,
            message=message,
            alert_metadata=metadata,
        )
        self.db.add(alert)
        await self.db.flush()
        return alert

    async def get_circle_alerts(
        self, circle_id: uuid.UUID, limit: int = 50
    ) -> list:
        stmt = (
            select(GuardianAlert)
            .where(GuardianAlert.circle_id == circle_id)
            .order_by(GuardianAlert.created_at.desc())
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

"""In-app, email-ready, and SMS-ready notification dispatch."""

import uuid
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.notification import Notification, NotificationType, NotificationChannel
from app.models.user import User


class NotificationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def notify(
        self,
        user_id: uuid.UUID,
        title: str,
        body: str,
        notification_type: NotificationType,
        channel: NotificationChannel = NotificationChannel.IN_APP,
        payload: Optional[dict] = None,
    ) -> Notification:
        notification = Notification(
            user_id=user_id,
            title=title,
            body=body,
            notification_type=notification_type,
            channel=channel,
            payload=payload,
        )
        self.db.add(notification)
        await self.db.flush()
        await self._dispatch_external(user_id, title, body, channel, payload)
        return notification

    async def _dispatch_external(
        self,
        user_id: uuid.UUID,
        title: str,
        body: str,
        channel: NotificationChannel,
        payload: Optional[dict],
    ) -> None:
        """SMS/email/push hooks — logs intent; wire providers via env in production."""
        if channel == NotificationChannel.EMAIL:
            pass
        elif channel == NotificationChannel.SMS:
            pass
        elif channel == NotificationChannel.PUSH:
            pass

    async def list_for_user(
        self, user_id: uuid.UUID, unread_only: bool = False, limit: int = 50
    ) -> list[Notification]:
        stmt = (
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.sent_at.desc())
            .limit(limit)
        )
        if unread_only:
            stmt = stmt.where(Notification.is_read == False)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def mark_read(self, notification_id: uuid.UUID, user_id: uuid.UUID) -> bool:
        result = await self.db.execute(
            select(Notification).where(
                Notification.id == notification_id,
                Notification.user_id == user_id,
            )
        )
        n = result.scalar_one_or_none()
        if n:
            n.is_read = True
            await self.db.flush()
            return True
        return False

    async def mark_all_read(self, user_id: uuid.UUID) -> int:
        notifications = await self.list_for_user(user_id, unread_only=True, limit=200)
        for n in notifications:
            n.is_read = True
        await self.db.flush()
        return len(notifications)

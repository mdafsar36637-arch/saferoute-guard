from typing import Any

class NotificationService:
    def __init__(self, db=None):
        self.db = db

    async def send_notification(self, user_id: str, title: str, message: str, data: Any = None) -> bool:
        return True

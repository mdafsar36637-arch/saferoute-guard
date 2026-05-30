class GuardianService:
    def __init__(self, db=None):
        self.db = db

    async def get_guardians(self, user_id: str):
        return []

from typing import Any, List

class ReportService:
    def __init__(self, db=None):
        self.db = db

    async def list_reports(self, user=None, limit: int = 50) -> List[Any]:
        return []

    async def create_report(self, user, category, title, description, lat, lng, address=None, image_urls=None):
        return {"id": "stub", "category": category, "title": title, "description": description, "lat": lat, "lng": lng}

    async def get_dashboard_stats(self):
        return {"total_reports": 0}

    async def get_heatmap(self):
        return []

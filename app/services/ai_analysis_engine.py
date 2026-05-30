from typing import Tuple
from app.models.report import ReportCategory, SeverityLevel

class AIAnalysisEngine:
    def __init__(self):
        pass

    def suggest_category(self, description: str, title: str = "") -> Tuple[ReportCategory, float]:
        text = (title + " " + description).lower()
        for cat in ReportCategory:
            if cat.value in text:
                return cat, 0.9
        return ReportCategory.OTHER if hasattr(ReportCategory, 'OTHER') else ReportCategory.POTHOLE, 0.4

    def detect_severity(self, description: str, category: ReportCategory) -> SeverityLevel:
        text = description.lower()
        if "urgent" in text or "emergency" in text:
            return SeverityLevel.CRITICAL
        if "severe" in text or "danger" in text:
            return SeverityLevel.HIGH
        return SeverityLevel.LOW

    def compute_priority_score(self, severity: SeverityLevel, fake_score: float) -> float:
        mapping = {SeverityLevel.CRITICAL: 95, SeverityLevel.HIGH: 75, SeverityLevel.MEDIUM: 50, SeverityLevel.LOW: 25}
        base = mapping.get(severity, 25)
        return max(0, min(100, base * (1 - fake_score * 0.5)))

    def detect_fake_score(self, description: str, title: str) -> float:
        if not description or len(description.strip()) < 10:
            return 0.3
        return 0.0

    async def generate_summary(self, title: str, description: str, category: str, severity: str):
        return (f"Summary for {title}", ["Verify on-site", "Assign to municipality"]) 

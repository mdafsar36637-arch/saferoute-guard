"""
AI Analysis Engine - classifies reports, detects severity, duplicates, and fake reports.
Uses rule-based NLP with optional Gemini enhancement.
"""

import re
from typing import Optional
from app.models.report import ReportCategory, SeverityLevel
from app.services.gemini_service import GeminiService


CATEGORY_KEYWORDS: dict[ReportCategory, list[str]] = {
    ReportCategory.POTHOLE: ["pothole", "hole in road", "road damage", "bump"],
    ReportCategory.DAMAGED_ROAD: ["crack", "broken road", "damaged road", "sinkhole"],
    ReportCategory.GARBAGE: ["garbage", "trash", "waste", "dump", "litter"],
    ReportCategory.FLOODING: ["flood", "waterlogged", "submerged", "drain overflow"],
    ReportCategory.WATER_LEAKAGE: ["leak", "pipe burst", "water leak", "sewage"],
    ReportCategory.BROKEN_STREETLIGHT: ["streetlight", "street light", "dark street", "lamp"],
    ReportCategory.PUBLIC_SAFETY: ["crime", "harassment", "unsafe", "theft", "assault"],
    ReportCategory.ACCIDENT: ["accident", "collision", "crash", "injured"],
    ReportCategory.CONSTRUCTION: ["construction", "barricade", "road work"],
    ReportCategory.TRAFFIC: ["traffic", "congestion", "jam", "gridlock"],
}

SEVERITY_KEYWORDS: dict[SeverityLevel, list[str]] = {
    SeverityLevel.CRITICAL: ["emergency", "urgent", "injured", "fire", "collapse", "death"],
    SeverityLevel.HIGH: ["dangerous", "severe", "blocked", "major"],
    SeverityLevel.MEDIUM: ["moderate", "needs repair"],
    SeverityLevel.LOW: ["minor", "small", "cosmetic"],
}

FAKE_INDICATORS = [
    r"test\s*report",
    r"fake\s*report",
    r"asdf{3,}",
    r"^.{0,15}$",
    r"lorem ipsum",
]


class AIAnalysisEngine:
    """Analyzes citizen reports for classification, priority, and fraud detection."""

    def __init__(self):
        self.gemini = GeminiService()

    def suggest_category(self, description: str, title: str = "") -> tuple[ReportCategory, float]:
        text = f"{title} {description}".lower()
        scores: dict[ReportCategory, int] = {}
        for category, keywords in CATEGORY_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in text)
            if score:
                scores[category] = score
        if not scores:
            return ReportCategory.OTHER, 0.4
        best = max(scores, key=scores.get)
        confidence = min(0.95, 0.5 + scores[best] * 0.15)
        return best, confidence

    def detect_severity(self, description: str, category: ReportCategory) -> SeverityLevel:
        text = description.lower()
        for level in (SeverityLevel.CRITICAL, SeverityLevel.HIGH, SeverityLevel.MEDIUM, SeverityLevel.LOW):
            if any(kw in text for kw in SEVERITY_KEYWORDS[level]):
                return level
        if category in (ReportCategory.ACCIDENT, ReportCategory.PUBLIC_SAFETY, ReportCategory.FLOODING):
            return SeverityLevel.HIGH
        if category in (ReportCategory.BROKEN_STREETLIGHT, ReportCategory.POTHOLE):
            return SeverityLevel.MEDIUM
        return SeverityLevel.LOW

    def compute_priority_score(self, severity: SeverityLevel, fake_score: float) -> float:
        base = {
            SeverityLevel.CRITICAL: 95,
            SeverityLevel.HIGH: 75,
            SeverityLevel.MEDIUM: 50,
            SeverityLevel.LOW: 25,
        }[severity]
        return max(0, min(100, base * (1 - fake_score * 0.5)))

    def detect_fake_score(self, description: str, title: str) -> float:
        text = f"{title} {description}".lower()
        score = 0.0
        for pattern in FAKE_INDICATORS:
            if re.search(pattern, text, re.IGNORECASE):
                score += 0.35
        if len(description.strip()) < 20:
            score += 0.2
        return min(1.0, score)

    async def generate_summary(
        self, title: str, description: str, category: str, severity: str
    ) -> tuple[str, list[str]]:
        prompt_data = {
            "title": title,
            "description": description,
            "category": category,
            "severity": severity,
        }
        summary = await self.gemini.analyze_route_safety(
            {
                "route_type": "citizen_report",
                "distance_km": category,
                "duration_minutes": severity,
                "safety_score": 50,
                "crime_risk_score": 50,
                "lighting_score": 50,
                "risk_factors": [title, description[:200]],
            }
        )
        recommendations = [
            f"Assign to {self._department_for_category(category)} department",
            "Verify report with on-site inspection",
            "Update citizens when status changes",
        ]
        return summary, recommendations

    def _department_for_category(self, category: str) -> str:
        mapping = {
            "pothole": "Public Works",
            "damaged_road": "Public Works",
            "garbage": "Sanitation",
            "flooding": "Disaster Management",
            "water_leakage": "Water Supply",
            "broken_streetlight": "Electrical",
            "public_safety": "Police",
            "accident": "Traffic Police",
            "construction": "Urban Planning",
            "traffic": "Traffic Management",
        }
        return mapping.get(category, "Municipal Services")

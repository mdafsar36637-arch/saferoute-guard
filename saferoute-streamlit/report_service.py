"""Citizen report management with AI analysis and duplicate detection."""

import math
import uuid
from datetime import datetime, timedelta
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from app.models.report import (
    CitizenReport,
    Incident,
    ReportCategory,
    SeverityLevel,
    ReportStatus,
    IncidentStatus,
)
from app.models.user import User
from app.services.ai_analysis_engine import AIAnalysisEngine


class ReportService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.ai = AIAnalysisEngine()

    async def create_report(
        self,
        user: User,
        category: str,
        title: str,
        description: str,
        lat: float,
        lng: float,
        address: Optional[str] = None,
        image_urls: Optional[list] = None,
        video_urls: Optional[list] = None,
    ) -> CitizenReport:
        try:
            category_enum = ReportCategory(category)
        except ValueError:
            category_enum = ReportCategory.OTHER

        suggested, confidence = self.ai.suggest_category(description, title)
        if confidence > 0.6 and category_enum == ReportCategory.OTHER:
            category_enum = suggested

        severity = self.ai.detect_severity(description, category_enum)
        fake_score = self.ai.detect_fake_score(description, title)
        priority = self.ai.compute_priority_score(severity, fake_score)

        duplicate_id = await self._find_duplicate(lat, lng, category_enum)

        ai_summary, ai_recs = await self.ai.generate_summary(
            title, description, category_enum.value, severity.value
        )

        report = CitizenReport(
            user_id=user.id,
            category=category_enum,
            suggested_category=suggested if suggested != category_enum else None,
            severity=severity,
            status=ReportStatus.DUPLICATE if duplicate_id else ReportStatus.SUBMITTED,
            title=title,
            description=description,
            lat=lat,
            lng=lng,
            address=address,
            image_urls=image_urls or [],
            video_urls=video_urls or [],
            ai_summary=ai_summary,
            ai_recommendations=ai_recs,
            duplicate_of_id=duplicate_id,
            is_flagged_fake=fake_score > 0.7,
            fake_score=fake_score,
            priority_score=priority,
            assigned_department=self.ai._department_for_category(category_enum.value),
        )
        self.db.add(report)
        await self.db.flush()

        if not duplicate_id and severity in (SeverityLevel.CRITICAL, SeverityLevel.HIGH):
            incident = Incident(
                report_id=report.id,
                status=IncidentStatus.OPEN,
                department=report.assigned_department,
            )
            self.db.add(incident)
            await self.db.flush()

        return report

    async def _find_duplicate(
        self, lat: float, lng: float, category: ReportCategory, radius_m: float = 100
    ) -> Optional[uuid.UUID]:
        since = datetime.utcnow() - timedelta(days=7)
        stmt = select(CitizenReport).where(
            CitizenReport.category == category,
            CitizenReport.created_at >= since,
            CitizenReport.status != ReportStatus.REJECTED,
        )
        result = await self.db.execute(stmt)
        for existing in result.scalars().all():
            dist = self._haversine_m(lat, lng, existing.lat, existing.lng)
            if dist <= radius_m:
                return existing.id
        return None

    @staticmethod
    def _haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
        r = 6371000
        p1, p2 = math.radians(lat1), math.radians(lat2)
        dlat = math.radians(lat2 - lat1)
        dlng = math.radians(lng2 - lng1)
        a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlng / 2) ** 2
        return 2 * r * math.asin(math.sqrt(a))

    async def list_reports(
        self,
        user: Optional[User] = None,
        status: Optional[str] = None,
        category: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[CitizenReport]:
        stmt = select(CitizenReport).order_by(CitizenReport.created_at.desc())
        if user and user.role.value == "citizen":
            stmt = stmt.where(CitizenReport.user_id == user.id)
        if status:
            try:
                stmt = stmt.where(CitizenReport.status == ReportStatus(status))
            except ValueError:
                pass
        if category:
            try:
                stmt = stmt.where(CitizenReport.category == ReportCategory(category))
            except ValueError:
                pass
        stmt = stmt.offset(offset).limit(limit)
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_report(self, report_id: uuid.UUID) -> Optional[CitizenReport]:
        result = await self.db.execute(
            select(CitizenReport).where(CitizenReport.id == report_id)
        )
        return result.scalar_one_or_none()

    async def update_report(
        self, report: CitizenReport, **kwargs
    ) -> CitizenReport:
        for key, value in kwargs.items():
            if value is None:
                continue
            if key == "status":
                report.status = ReportStatus(value)
                if report.status == ReportStatus.RESOLVED:
                    report.resolved_at = datetime.utcnow()
            elif key == "severity":
                report.severity = SeverityLevel(value)
            else:
                setattr(report, key, value)
        report.updated_at = datetime.utcnow()
        await self.db.flush()
        return report

    async def get_dashboard_stats(self) -> dict:
        total = await self.db.scalar(select(func.count()).select_from(CitizenReport))
        active = await self.db.scalar(
            select(func.count()).select_from(CitizenReport).where(
                CitizenReport.status.in_([
                    ReportStatus.SUBMITTED,
                    ReportStatus.UNDER_REVIEW,
                    ReportStatus.ASSIGNED,
                    ReportStatus.IN_PROGRESS,
                ])
            )
        )
        resolved = await self.db.scalar(
            select(func.count()).select_from(CitizenReport).where(
                CitizenReport.status == ReportStatus.RESOLVED
            )
        )
        critical = await self.db.scalar(
            select(func.count()).select_from(CitizenReport).where(
                CitizenReport.severity == SeverityLevel.CRITICAL
            )
        )

        cat_result = await self.db.execute(
            select(CitizenReport.category, func.count())
            .group_by(CitizenReport.category)
        )
        by_category = {row[0].value: row[1] for row in cat_result.all()}

        dept_result = await self.db.execute(
            select(CitizenReport.assigned_department, func.count())
            .where(CitizenReport.assigned_department.isnot(None))
            .group_by(CitizenReport.assigned_department)
        )
        by_department = {row[0]: row[1] for row in dept_result.all()}

        trend = []
        for i in range(6, -1, -1):
            day = datetime.utcnow().date() - timedelta(days=i)
            day_start = datetime.combine(day, datetime.min.time())
            day_end = day_start + timedelta(days=1)
            count = await self.db.scalar(
                select(func.count()).select_from(CitizenReport).where(
                    and_(
                        CitizenReport.created_at >= day_start,
                        CitizenReport.created_at < day_end,
                    )
                )
            )
            trend.append({"date": day.isoformat(), "count": count or 0})

        avg_priority = await self.db.scalar(
            select(func.avg(CitizenReport.priority_score)).select_from(CitizenReport)
        )
        city_risk = 100 - (avg_priority or 50)

        return {
            "total_reports": total or 0,
            "active_reports": active or 0,
            "resolved_reports": resolved or 0,
            "critical_reports": critical or 0,
            "city_risk_score": round(city_risk, 1),
            "reports_by_category": by_category,
            "reports_by_department": by_department,
            "trend_last_7_days": trend,
        }

    async def get_heatmap(self, limit: int = 500) -> list[dict]:
        result = await self.db.execute(
            select(CitizenReport)
            .where(CitizenReport.status != ReportStatus.REJECTED)
            .order_by(CitizenReport.created_at.desc())
            .limit(limit)
        )
        points = []
        for r in result.scalars().all():
            weight = {
                SeverityLevel.CRITICAL: 1.0,
                SeverityLevel.HIGH: 0.75,
                SeverityLevel.MEDIUM: 0.5,
                SeverityLevel.LOW: 0.25,
            }.get(r.severity, 0.5)
            points.append({
                "lat": r.lat,
                "lng": r.lng,
                "weight": weight,
                "category": r.category.value,
            })
        return points

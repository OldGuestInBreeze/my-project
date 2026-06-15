from __future__ import annotations

from sqlalchemy import func
from sqlalchemy.orm import Session

from ..models import CompanyRecord, CrawlLog, CrawlTask, ProxyPoolItem, TaskStatus


class StatsService:
    def __init__(self, db: Session):
        self.db = db

    def dashboard(self, queue_size: int, recent_logs: int = 8) -> dict:
        total_companies = self.db.query(func.count(CompanyRecord.id)).scalar() or 0
        total_tasks = self.db.query(func.count(CrawlTask.id)).scalar() or 0
        running_tasks = self.db.query(func.count(CrawlTask.id)).filter(CrawlTask.status == TaskStatus.running).scalar() or 0
        failed_tasks = self.db.query(func.count(CrawlTask.id)).filter(CrawlTask.status == TaskStatus.failed).scalar() or 0
        active_proxies = self.db.query(func.count(ProxyPoolItem.id)).filter(ProxyPoolItem.active.is_(True)).scalar() or 0
        success_tasks = self.db.query(func.count(CrawlTask.id)).filter(CrawlTask.status == TaskStatus.completed).scalar() or 0
        completed_tasks = self.db.query(func.count(CrawlTask.id)).filter(CrawlTask.status.in_([TaskStatus.completed, TaskStatus.partial_failed, TaskStatus.failed])).scalar() or 0
        success_rate = (success_tasks / completed_tasks * 100.0) if completed_tasks else 0.0
        logs = self.db.query(CrawlLog).order_by(CrawlLog.started_at.desc()).limit(recent_logs).all()
        return {
            "total_companies": total_companies,
            "total_tasks": total_tasks,
            "running_tasks": running_tasks,
            "failed_tasks": failed_tasks,
            "active_proxies": active_proxies,
            "success_rate": round(success_rate, 2),
            "queue_size": queue_size,
            "recent_logs": logs,
        }

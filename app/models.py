from __future__ import annotations

from datetime import datetime
from enum import Enum

from sqlalchemy import Boolean, DateTime, Enum as SAEnum, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class UserRole(str, Enum):
    super_admin = "super_admin"      # 超级管理员：用户管理、系统配置、完整审计
    config_admin = "config_admin"    # 配置管理员：网站配置、代理池管理
    ops_user = "ops_user"            # 运维人员：任务监控、日志查看、故障排查
    business_user = "business_user" # 业务用户：提交任务、查看结果、导出数据
    auditor = "auditor"              # 审计员：只读访问日志和审计事件


class TaskStatus(str, Enum):
    queued = "queued"
    running = "running"
    completed = "completed"
    partial_failed = "partial_failed"
    failed = "failed"


class SiteConfig(Base):
    __tablename__ = "site_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    domain: Mapped[str] = mapped_column(String(255), index=True)
    list_url_template: Mapped[str] = mapped_column(String(500))
    detail_url_template: Mapped[str] = mapped_column(String(500), default="")
    request_interval: Mapped[float] = mapped_column(Float, default=1.5)
    headers_json: Mapped[str] = mapped_column(Text, default="{}")
    field_mapping_json: Mapped[str] = mapped_column(Text, default="{}")
    list_xpath: Mapped[str] = mapped_column(String(255), default="")
    detail_xpath: Mapped[str] = mapped_column(String(255), default="")
    captcha_mode: Mapped[str] = mapped_column(String(50), default="ocr")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    tasks: Mapped[list["CrawlTask"]] = relationship(back_populates="site")


class ProxyPoolItem(Base):
    __tablename__ = "proxy_pool_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    host: Mapped[str] = mapped_column(String(255), index=True)
    port: Mapped[int] = mapped_column(Integer)
    username: Mapped[str | None] = mapped_column(String(255), nullable=True)
    password: Mapped[str | None] = mapped_column(String(255), nullable=True)
    protocol: Mapped[str] = mapped_column(String(20), default="http")
    failure_count: Mapped[int] = mapped_column(Integer, default=0)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class CrawlTask(Base):
    __tablename__ = "crawl_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_uid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("site_configs.id"), index=True)
    submitted_by: Mapped[str] = mapped_column(String(64), default="system")
    priority: Mapped[int] = mapped_column(Integer, default=5)
    status: Mapped[TaskStatus] = mapped_column(SAEnum(TaskStatus), default=TaskStatus.queued)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    max_retry: Mapped[int] = mapped_column(Integer, default=3)
    company_name: Mapped[str] = mapped_column(String(200), index=True)
    company_batch: Mapped[str] = mapped_column(Text, default="")
    source_url: Mapped[str] = mapped_column(String(500), default="")
    error_message: Mapped[str] = mapped_column(Text, default="")
    total_items: Mapped[int] = mapped_column(Integer, default=0)
    completed_items: Mapped[int] = mapped_column(Integer, default=0)
    failed_items: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    site: Mapped[SiteConfig] = relationship(back_populates="tasks")
    logs: Mapped[list["CrawlLog"]] = relationship(back_populates="task")


class CompanyRecord(Base):
    __tablename__ = "company_records"
    __table_args__ = (
        UniqueConstraint("unified_social_credit_code", name="uq_company_credit_code"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    company_name: Mapped[str] = mapped_column(String(200), index=True)
    unified_social_credit_code: Mapped[str | None] = mapped_column(String(32), unique=True, index=True, nullable=True)
    legal_representative: Mapped[str | None] = mapped_column(String(100), nullable=True)
    registered_capital: Mapped[float | None] = mapped_column(Float, nullable=True)
    establishment_date: Mapped[str | None] = mapped_column(String(20), nullable=True)
    registered_address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    business_scope: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_site: Mapped[str] = mapped_column(String(100), default="")
    source_url: Mapped[str] = mapped_column(String(500), default="")
    source_task_uid: Mapped[str] = mapped_column(String(64), default="")
    latest_payload_json: Mapped[str] = mapped_column(Text, default="{}")
    fingerprint: Mapped[str] = mapped_column(String(128), index=True, default="")
    deduped_from: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class CrawlLog(Base):
    __tablename__ = "crawl_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    task_uid: Mapped[str] = mapped_column(String(64), ForeignKey("crawl_tasks.task_uid"), index=True)
    level: Mapped[str] = mapped_column(String(20), default="INFO")
    message: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(String(500), default="")
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extra_json: Mapped[str] = mapped_column(Text, default="{}")

    task: Mapped[CrawlTask] = relationship(back_populates="logs")


class ExportJob(Base):
    __tablename__ = "export_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    job_uid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    export_type: Mapped[str] = mapped_column(String(20), default="xlsx")
    file_name: Mapped[str] = mapped_column(String(255), default="")
    file_path: Mapped[str] = mapped_column(String(500), default="")
    status: Mapped[str] = mapped_column(String(20), default="pending")
    requested_by: Mapped[str] = mapped_column(String(64), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    error_message: Mapped[str] = mapped_column(Text, default="")


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    event_type: Mapped[str] = mapped_column(String(100), index=True)
    actor: Mapped[str] = mapped_column(String(64), default="system")
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class UserAccount(Base):
    __tablename__ = "user_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(100), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(SAEnum(UserRole), default=UserRole.business_user)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class Settings:
    """Runtime settings for the crawler management system."""

    base_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parent.parent)
    app_name: str = os.getenv("APP_NAME", "企业真实性信息抓取管理系统")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./crawler.db")
    secret_key: str = os.getenv("SECRET_KEY", "change-this-secret-in-production")
    access_token_expire_minutes: int = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))
    frontend_origin: str = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
    export_dir: Path = field(default_factory=lambda: Path(os.getenv("EXPORT_DIR", "exports")))
    upload_dir: Path = field(default_factory=lambda: Path(os.getenv("UPLOAD_DIR", "uploads")))
    sample_mode: bool = os.getenv("SAMPLE_MODE", "1") == "1"
    allow_external_network: bool = os.getenv("ALLOW_EXTERNAL_NETWORK", "0") == "1"
    default_request_interval: float = float(os.getenv("DEFAULT_REQUEST_INTERVAL", "1.5"))
    max_export_rows: int = int(os.getenv("MAX_EXPORT_ROWS", "1000"))
    queue_poll_seconds: float = float(os.getenv("QUEUE_POLL_SECONDS", "0.5"))
    report_title: str = os.getenv("REPORT_TITLE", "企业真实性信息核查报告")
    ldap_url: str | None = os.getenv("LDAP_URL")
    ldap_base_dn: str | None = os.getenv("LDAP_BASE_DN")
    ldap_bind_dn: str | None = os.getenv("LDAP_BIND_DN")
    ldap_bind_password: str | None = os.getenv("LDAP_BIND_PASSWORD")
    redis_url: str | None = os.getenv("REDIS_URL")
    mongo_url: str | None = os.getenv("MONGO_URL")

    def __post_init__(self) -> None:
        if not self.export_dir.is_absolute():
            self.export_dir = (self.base_dir / self.export_dir).resolve()
        else:
            self.export_dir = self.export_dir.resolve()

        if not self.upload_dir.is_absolute():
            self.upload_dir = (self.base_dir / self.upload_dir).resolve()
        else:
            self.upload_dir = self.upload_dir.resolve()

        self.export_dir.mkdir(parents=True, exist_ok=True)
        self.upload_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()

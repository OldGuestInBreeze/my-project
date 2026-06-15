from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .models import TaskStatus, UserRole
from .utils.validation import (
    validate_company_name,
    validate_credit_code,
    validate_establishment_date,
    validate_export_format,
    validate_password,
    validate_proxy,
    validate_proxy_host,
    validate_request_interval,
    validate_url,
    validate_username,
    validate_xpath,
)


class MessageResponse(BaseModel):
    message: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserRead"


class UserRead(BaseModel):
    id: int
    username: str
    full_name: str
    role: UserRole
    is_active: bool


class LoginRequest(BaseModel):
    username: str
    password: str

    @field_validator("username")
    @classmethod
    def _validate_username(cls, value: str) -> str:
        if not validate_username(value):
            raise ValueError("用户名必须为4-20位字母、数字或下划线")
        return value

    @field_validator("password")
    @classmethod
    def _validate_password(cls, value: str) -> str:
        if not validate_password(value):
            raise ValueError("密码长度需为8-20位，且至少包含大小写字母、数字、特殊字符中的3类")
        return value


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


class SiteConfigBase(BaseModel):
    name: str = Field(..., max_length=100)
    domain: str = Field(..., max_length=255)
    list_url_template: str = Field(..., max_length=500)
    detail_url_template: str = Field(default="", max_length=500)
    request_interval: float = Field(default=1.5, ge=0.5, le=60.0)
    headers_json: dict[str, Any] = Field(default_factory=dict)
    field_mapping_json: dict[str, Any] = Field(default_factory=dict)
    list_xpath: str = Field(default="", max_length=255)
    detail_xpath: str = Field(default="", max_length=255)
    captcha_mode: str = Field(default="ocr", max_length=50)
    active: bool = True

    @field_validator("domain")
    @classmethod
    def _validate_domain(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("域名不能为空")
        return value

    @field_validator("list_url_template", "detail_url_template")
    @classmethod
    def _validate_urls(cls, value: str) -> str:
        if value and not validate_url(value):
            raise ValueError("URL 必须以 http:// 或 https:// 开头")
        return value

    @field_validator("request_interval")
    @classmethod
    def _validate_interval(cls, value: float) -> float:
        if not validate_request_interval(value):
            raise ValueError("请求间隔必须在 0.5~60.0 秒之间")
        return value

    @field_validator("list_xpath", "detail_xpath")
    @classmethod
    def _validate_xpath(cls, value: str) -> str:
        if value and not validate_xpath(value):
            raise ValueError("XPath 表达式不合法")
        return value


class SiteConfigCreate(SiteConfigBase):
    pass


class SiteConfigUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=100)
    domain: str | None = Field(default=None, max_length=255)
    list_url_template: str | None = Field(default=None, max_length=500)
    detail_url_template: str | None = Field(default=None, max_length=500)
    request_interval: float | None = Field(default=None, ge=0.5, le=60.0)
    headers_json: dict[str, Any] | None = None
    field_mapping_json: dict[str, Any] | None = None
    list_xpath: str | None = Field(default=None, max_length=255)
    detail_xpath: str | None = Field(default=None, max_length=255)
    captcha_mode: str | None = Field(default=None, max_length=50)
    active: bool | None = None

    @field_validator("domain")
    @classmethod
    def _validate_domain(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("域名不能为空")
        return value

    @field_validator("list_url_template", "detail_url_template")
    @classmethod
    def _validate_urls(cls, value: str | None) -> str | None:
        if value and not validate_url(value):
            raise ValueError("URL 必须以 http:// 或 https:// 开头")
        return value

    @field_validator("request_interval")
    @classmethod
    def _validate_interval(cls, value: float | None) -> float | None:
        if value is not None and not validate_request_interval(value):
            raise ValueError("请求间隔必须在 0.5~60.0 秒之间")
        return value

    @field_validator("list_xpath", "detail_xpath")
    @classmethod
    def _validate_xpath(cls, value: str | None) -> str | None:
        if value and not validate_xpath(value):
            raise ValueError("XPath 表达式不合法")
        return value


class SiteConfigRead(SiteConfigBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProxyBase(BaseModel):
    host: str
    port: int = Field(..., ge=1, le=65535)
    username: str | None = None
    password: str | None = None
    protocol: Literal["http", "https", "socks5"] = "http"
    active: bool = True

    @field_validator("host")
    @classmethod
    def _validate_host(cls, value: str) -> str:
        if not validate_proxy_host(value):
            raise ValueError("代理主机必须是合法 IPv4 地址")
        return value


class ProxyCreate(ProxyBase):
    pass


class ProxyRead(ProxyBase):
    password: str | None = Field(default=None, exclude=True)
    id: int
    failure_count: int
    last_checked_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CrawlSubmitRequest(BaseModel):
    site_id: int
    company_name: str | None = None
    company_names: list[str] | None = None
    priority: int = Field(default=5, ge=1, le=10)
    submitted_by: str | None = None

    @field_validator("company_name")
    @classmethod
    def _validate_company_name(cls, value: str | None) -> str | None:
        if value is not None and not validate_company_name(value):
            raise ValueError("企业名称不能为空且长度不能超过200")
        return value

    @field_validator("company_names")
    @classmethod
    def _validate_company_names(cls, value: list[str] | None) -> list[str] | None:
        if value is not None and len(value) == 0:
            raise ValueError("批量企业名称不能为空")
        for item in value or []:
            if not validate_company_name(item):
                raise ValueError("批量企业名称中存在非法值")
        return value


class TaskRead(BaseModel):
    id: int
    task_uid: str
    site_id: int
    submitted_by: str
    priority: int
    status: TaskStatus
    retry_count: int
    max_retry: int
    company_name: str
    company_batch: str
    source_url: str
    error_message: str
    total_items: int
    completed_items: int
    failed_items: int
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None

    model_config = ConfigDict(from_attributes=True)


class CompanyRecordRead(BaseModel):
    id: int
    company_name: str
    unified_social_credit_code: str | None
    legal_representative: str | None
    registered_capital: float | None
    establishment_date: str | None
    registered_address: str | None
    business_scope: str | None
    source_site: str
    source_url: str
    source_task_uid: str
    latest_payload_json: str
    fingerprint: str
    deduped_from: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CompanyQuery(BaseModel):
    keyword: str | None = None
    credit_code: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)

    @field_validator("credit_code")
    @classmethod
    def _validate_credit_code(cls, value: str | None) -> str | None:
        if value is not None and not validate_credit_code(value):
            raise ValueError("统一社会信用代码格式不合法")
        return value

    @field_validator("start_date", "end_date")
    @classmethod
    def _validate_dates(cls, value: str | None) -> str | None:
        if value is not None and not validate_establishment_date(value):
            raise ValueError("日期格式不合法")
        return value


class PaginatedCompanies(BaseModel):
    total: int
    page: int
    page_size: int
    items: list[CompanyRecordRead]


class LogRead(BaseModel):
    id: int
    task_uid: str
    level: str
    message: str
    url: str
    status_code: int | None
    started_at: datetime
    finished_at: datetime | None
    duration_ms: int | None
    extra_json: str

    model_config = ConfigDict(from_attributes=True)


class LogQuery(BaseModel):
    task_uid: str | None = None
    level: str | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)


class ExportRequest(BaseModel):
    format: str = Field(default="xlsx")
    keyword: str | None = None
    credit_code: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    ids: list[int] | None = None
    requested_by: str | None = None

    @field_validator("format")
    @classmethod
    def _validate_format(cls, value: str) -> str:
        if not validate_export_format(value):
            raise ValueError("导出格式仅支持 xlsx 和 pdf")
        return value.lower()


class ExportJobRead(BaseModel):
    id: int
    job_uid: str
    export_type: str
    file_name: str
    file_path: str
    status: str
    requested_by: str
    created_at: datetime
    finished_at: datetime | None
    error_message: str

    model_config = ConfigDict(from_attributes=True)


class DashboardStats(BaseModel):
    total_companies: int
    total_tasks: int
    running_tasks: int
    failed_tasks: int
    active_proxies: int
    success_rate: float
    queue_size: int
    recent_logs: list[LogRead]


class ValidationResult(BaseModel):
    valid: bool
    messages: list[str]
    preview: dict[str, Any] | None = None


class SubmitResponse(BaseModel):
    task_uids: list[str]
    status: str
    queued: int


class BatchUploadResponse(BaseModel):
    task_uids: list[str]
    skipped: int
    accepted: int
    errors: list[str]


class ExportResponse(BaseModel):
    job_uid: str
    file_name: str
    download_url: str
    status: str


class HealthResponse(BaseModel):
    status: str
    app_name: str
    sample_mode: bool


class CrawlPreviewRequest(BaseModel):
    site_id: int
    html: str
    source_type: Literal["html", "json"] = "html"

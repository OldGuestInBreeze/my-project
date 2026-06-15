from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .config import settings
from .database import SessionLocal, get_db, init_db
from .models import AuditEvent, CompanyRecord, CrawlLog, CrawlTask, ExportJob, ProxyPoolItem, SiteConfig, TaskStatus, UserRole
from .schemas import (
    BatchUploadResponse,
    CompanyQuery,
    CompanyRecordRead,
    CrawlPreviewRequest,
    CrawlSubmitRequest,
    DashboardStats,
    ExportJobRead,
    ExportRequest,
    ExportResponse,
    HealthResponse,
    LogQuery,
    LogRead,
    LoginRequest,
    LoginResponse,
    MessageResponse,
    PaginatedCompanies,
    ProxyCreate,
    ProxyRead,
    SiteConfigCreate,
    SiteConfigUpdate,
    SubmitResponse,
    TaskRead,
    TokenResponse,
    UserRead,
    ValidationResult,
)
from .services.audit import record_audit
from .services.auth import AuthenticatedUser, create_access_token, get_current_user, login_user, require_roles
from .services.bootstrap import seed_database
from .services.core import dumps_json, loads_json, make_uid, utcnow
from .services.crawler import CaptchaRequiredError, CrawlerService
from .services.dedup import normalize_payload
from .services.export import ExportService
from .services.importer import parse_company_names_from_bytes
from .services.proxy import ProxyPoolService
from .services.stats import StatsService
from .services.task_queue import TaskQueueManager
from .services.samples import SAMPLE_SITE_NAME
from .utils.validation import (
    normalize_company_name,
    validate_company_name,
    validate_credit_code,
    validate_establishment_date,
    validate_export_format,
    validate_password,
    validate_proxy,
    validate_request_interval,
    validate_url,
    validate_username,
    validate_xpath,
)

frontend_dir = settings.base_dir / "frontend"
frontend_index = frontend_dir / "index.html"

task_queue_manager = TaskQueueManager(workers=5)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with SessionLocal() as db:
        seed_database(db)
    await task_queue_manager.start()
    try:
        yield
    finally:
        await task_queue_manager.stop()


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if frontend_dir.exists():
    app.mount("/frontend", StaticFiles(directory=str(frontend_dir)), name="frontend")


@app.get("/", include_in_schema=False, response_model=None)
async def root() -> Any:
    if frontend_index.exists():
        return FileResponse(frontend_index)
    return JSONResponse({"message": "Frontend not found"})


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", app_name=settings.app_name, sample_mode=settings.sample_mode)


@app.get("/api/health", response_model=HealthResponse)
async def api_health() -> HealthResponse:
    return await health()


@app.post("/api/auth/login", response_model=LoginResponse)
async def login(payload: LoginRequest, db: Session = Depends(get_db)) -> LoginResponse:
    user = login_user(db, payload.username, payload.password)
    token = create_access_token(user)
    return LoginResponse(access_token=token, token_type="bearer", user=user.to_schema())


@app.get("/api/auth/me", response_model=UserRead)
async def me(current_user: AuthenticatedUser = Depends(get_current_user)) -> UserRead:
    return current_user.to_schema()


@app.get("/api/dashboard", response_model=DashboardStats)
async def dashboard(
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> DashboardStats:
    stats = StatsService(db).dashboard(queue_size=task_queue_manager.size())
    return DashboardStats(
        total_companies=stats["total_companies"],
        total_tasks=stats["total_tasks"],
        running_tasks=stats["running_tasks"],
        failed_tasks=stats["failed_tasks"],
        active_proxies=stats["active_proxies"],
        success_rate=stats["success_rate"],
        queue_size=stats["queue_size"],
        recent_logs=[LogRead.model_validate(item) for item in stats["recent_logs"]],
    )


@app.get("/api/sites")
async def list_sites(
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[dict[str, Any]]:
    return [_serialize_site(site) for site in db.query(SiteConfig).order_by(SiteConfig.created_at.desc()).all()]


@app.get("/api/sites/{site_id}")
async def get_site(
    site_id: int,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, Any]:
    site = _get_site_or_404(db, site_id)
    return _serialize_site(site)


@app.post("/api/sites", dependencies=[Depends(require_roles(UserRole.config_admin, UserRole.super_admin))])
async def create_site(
    payload: SiteConfigCreate,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, Any]:
    existing = db.query(SiteConfig).filter(SiteConfig.name == payload.name).one_or_none()
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="站点名称已存在")
    site = SiteConfig(
        name=payload.name,
        domain=payload.domain,
        list_url_template=payload.list_url_template,
        detail_url_template=payload.detail_url_template,
        request_interval=payload.request_interval,
        headers_json=dumps_json(payload.headers_json),
        field_mapping_json=dumps_json(payload.field_mapping_json),
        list_xpath=payload.list_xpath,
        detail_xpath=payload.detail_xpath,
        captcha_mode=payload.captcha_mode,
        active=payload.active,
    )
    db.add(site)
    record_audit(db, "site_create", current_user.username, f"创建站点配置 {payload.name}")
    db.commit()
    db.refresh(site)
    return _serialize_site(site)


@app.put("/api/sites/{site_id}", dependencies=[Depends(require_roles(UserRole.config_admin, UserRole.super_admin))])
async def update_site(
    site_id: int,
    payload: SiteConfigUpdate,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, Any]:
    site = _get_site_or_404(db, site_id)
    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"] != site.name:
        exists = db.query(SiteConfig).filter(SiteConfig.name == updates["name"]).one_or_none()
        if exists is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="站点名称已存在")
    if "headers_json" in updates and updates["headers_json"] is not None:
        site.headers_json = dumps_json(updates["headers_json"])
        updates.pop("headers_json")
    if "field_mapping_json" in updates and updates["field_mapping_json"] is not None:
        site.field_mapping_json = dumps_json(updates["field_mapping_json"])
        updates.pop("field_mapping_json")
    for key, value in updates.items():
        setattr(site, key, value)
    record_audit(db, "site_update", current_user.username, f"更新站点配置 {site.name}")
    db.commit()
    db.refresh(site)
    return _serialize_site(site)


@app.delete("/api/sites/{site_id}", response_model=MessageResponse, dependencies=[Depends(require_roles(UserRole.config_admin, UserRole.super_admin))])
async def delete_site(
    site_id: int,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MessageResponse:
    site = _get_site_or_404(db, site_id)
    db.delete(site)
    record_audit(db, "site_delete", current_user.username, f"删除站点配置 {site.name}")
    db.commit()
    return MessageResponse(message="站点已删除")


@app.get("/api/proxies")
async def list_proxies(
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> list[dict[str, Any]]:
    proxies = db.query(ProxyPoolItem).order_by(ProxyPoolItem.created_at.desc()).all()
    return [ProxyRead.model_validate(proxy).model_dump(mode="json") for proxy in proxies]


@app.post("/api/proxies", dependencies=[Depends(require_roles(UserRole.config_admin, UserRole.super_admin))])
async def create_proxy(
    payload: ProxyCreate,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, Any]:
    service = ProxyPoolService(db)
    proxy = service.upsert_proxy(
        host=payload.host,
        port=payload.port,
        username=payload.username,
        password=payload.password,
        protocol=payload.protocol,
        active=payload.active,
    )
    record_audit(db, "proxy_create", current_user.username, f"新增代理 {payload.host}:{payload.port}")
    db.commit()
    db.refresh(proxy)
    return ProxyRead.model_validate(proxy).model_dump(mode="json")


@app.put("/api/proxies/{proxy_id}", dependencies=[Depends(require_roles(UserRole.config_admin, UserRole.super_admin))])
async def update_proxy(
    proxy_id: int,
    payload: ProxyCreate,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, Any]:
    proxy = db.query(ProxyPoolItem).filter(ProxyPoolItem.id == proxy_id).one_or_none()
    if proxy is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="代理不存在")
    proxy.host = payload.host
    proxy.port = payload.port
    proxy.username = payload.username
    proxy.password = payload.password
    proxy.protocol = payload.protocol
    proxy.active = payload.active
    record_audit(db, "proxy_update", current_user.username, f"更新代理 {payload.host}:{payload.port}")
    db.commit()
    db.refresh(proxy)
    return ProxyRead.model_validate(proxy).model_dump(mode="json")


@app.delete("/api/proxies/{proxy_id}", response_model=MessageResponse, dependencies=[Depends(require_roles(UserRole.config_admin, UserRole.super_admin))])
async def delete_proxy(
    proxy_id: int,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MessageResponse:
    proxy = db.query(ProxyPoolItem).filter(ProxyPoolItem.id == proxy_id).one_or_none()
    if proxy is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="代理不存在")
    db.delete(proxy)
    record_audit(db, "proxy_delete", current_user.username, f"删除代理 {proxy.host}:{proxy.port}")
    db.commit()
    return MessageResponse(message="代理已删除")


@app.post("/api/crawl", response_model=SubmitResponse)
async def submit_crawl(
    payload: CrawlSubmitRequest,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SubmitResponse:
    site = _get_site_or_404(db, payload.site_id)
    company_names = payload.company_names or ([payload.company_name] if payload.company_name else [])
    if not company_names:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="请提供企业名称或批量企业名单")
    normalized_names = [normalize_company_name(name) or name.strip() for name in company_names]
    task_uid = make_uid("task")
    task = CrawlTask(
        task_uid=task_uid,
        site_id=site.id,
        submitted_by=payload.submitted_by or current_user.username,
        priority=payload.priority,
        status=TaskStatus.queued,
        company_name=normalized_names[0],
        company_batch=dumps_json(normalized_names if len(normalized_names) > 1 else []),
        source_url=site.list_url_template,
    )
    db.add(task)
    record_audit(
        db,
        "crawl_submit",
        current_user.username,
        f"提交抓取任务 site={site.name}, companies={len(normalized_names)}",
    )
    db.commit()
    await task_queue_manager.enqueue(task_uid)
    return SubmitResponse(task_uids=[task_uid], status="queued", queued=1)


@app.post("/api/crawl/upload", response_model=BatchUploadResponse)
async def upload_crawl_file(
    site_id: int = Form(...),
    file: UploadFile = File(...),
    priority: int = Form(5),
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> BatchUploadResponse:
    site = _get_site_or_404(db, site_id)
    content = await file.read()
    company_names = parse_company_names_from_bytes(content, file.filename or "companies.xlsx")
    if not company_names:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="上传文件未解析到企业名称")
    payload = CrawlSubmitRequest(
        site_id=site.id,
        company_name=company_names[0],
        company_names=company_names,
        priority=priority,
        submitted_by=current_user.username,
    )
    result = await submit_crawl(payload=payload, db=db, current_user=current_user)
    return BatchUploadResponse(task_uids=result.task_uids, skipped=0, accepted=len(company_names), errors=[])


@app.post("/api/crawl/preview")
async def crawl_preview(
    payload: CrawlPreviewRequest,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, Any]:
    site = _get_site_or_404(db, payload.site_id)
    crawler = CrawlerService(db)
    fields = crawler.extract_fields(site=site, source_text=payload.html, source_type=payload.source_type)
    preview = crawler.preview(payload.html, payload.source_type)
    return {"site": _serialize_site(site), "fields": fields, "preview": preview, "source_type": payload.source_type}


@app.get("/api/tasks")
async def list_tasks(
    status_filter: str | None = Query(default=None, alias="status"),
    site_id: int | None = None,
    keyword: str | None = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, Any]:
    query = db.query(CrawlTask)
    if site_id is not None:
        query = query.filter(CrawlTask.site_id == site_id)
    if status_filter:
        try:
            status_value = TaskStatus(status_filter)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="任务状态不合法") from exc
        query = query.filter(CrawlTask.status == status_value)
    if keyword:
        like = f"%{keyword.strip()}%"
        query = query.filter(or_(CrawlTask.company_name.ilike(like), CrawlTask.task_uid.ilike(like)))
    total = query.count()
    items = query.order_by(CrawlTask.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [TaskRead.model_validate(item).model_dump(mode="json") for item in items],
    }


@app.get("/api/tasks/{task_uid}", response_model=TaskRead)
async def get_task(
    task_uid: str,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TaskRead:
    task = _get_task_or_404(db, task_uid)
    return TaskRead.model_validate(task)


@app.post("/api/tasks/{task_uid}/retry", response_model=MessageResponse, dependencies=[Depends(require_roles(UserRole.ops_user, UserRole.config_admin, UserRole.super_admin))])
async def retry_task(
    task_uid: str,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MessageResponse:
    task = _get_task_or_404(db, task_uid)
    task.status = TaskStatus.queued
    task.retry_count = 0
    task.error_message = ""
    task.started_at = None
    task.finished_at = None
    db.commit()
    await task_queue_manager.enqueue(task.task_uid)
    record_audit(db, "task_retry", current_user.username, f"重试任务 {task_uid}")
    db.commit()
    return MessageResponse(message="任务已重新入队")


@app.get("/api/companies")
async def list_companies(
    keyword: str | None = None,
    credit_code: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, Any]:
    query = db.query(CompanyRecord)
    if keyword:
        like = f"%{keyword.strip()}%"
        query = query.filter(
            or_(
                CompanyRecord.company_name.ilike(like),
                CompanyRecord.legal_representative.ilike(like),
                CompanyRecord.registered_address.ilike(like),
                CompanyRecord.business_scope.ilike(like),
            )
        )
    if credit_code:
        if not validate_credit_code(credit_code):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="统一社会信用代码格式不合法")
        query = query.filter(CompanyRecord.unified_social_credit_code == credit_code.upper())
    if start_date:
        if not validate_establishment_date(start_date):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="起始日期不合法")
        query = query.filter(CompanyRecord.establishment_date >= start_date)
    if end_date:
        if not validate_establishment_date(end_date):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="结束日期不合法")
        query = query.filter(CompanyRecord.establishment_date <= end_date)
    total = query.count()
    items = query.order_by(CompanyRecord.updated_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedCompanies(
        total=total,
        page=page,
        page_size=page_size,
        items=[CompanyRecordRead.model_validate(item) for item in items],
    ).model_dump(mode="json")


@app.get("/api/company/{company_id}", response_model=CompanyRecordRead)
async def get_company(
    company_id: int,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> CompanyRecordRead:
    company = db.query(CompanyRecord).filter(CompanyRecord.id == company_id).one_or_none()
    if company is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="企业不存在")
    return CompanyRecordRead.model_validate(company)


@app.get("/api/logs")
async def list_logs(
    task_uid: str | None = None,
    level: str | None = None,
    page: int = 1,
    page_size: int = 50,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, Any]:
    query = db.query(CrawlLog)
    if task_uid:
        query = query.filter(CrawlLog.task_uid == task_uid)
    if level:
        query = query.filter(CrawlLog.level == level.upper())
    total = query.count()
    items = query.order_by(CrawlLog.started_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [LogRead.model_validate(item).model_dump(mode="json") for item in items],
    }


@app.get("/api/audit-events")
async def list_audits(
    event_type: str | None = None,
    page: int = 1,
    page_size: int = 50,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, Any]:
    query = db.query(AuditEvent)
    if event_type:
        query = query.filter(AuditEvent.event_type == event_type)
    total = query.count()
    items = query.order_by(AuditEvent.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": item.id,
                "event_type": item.event_type,
                "actor": item.actor,
                "detail": item.detail,
                "created_at": item.created_at,
            }
            for item in items
        ],
    }


@app.post("/api/exports", response_model=ExportResponse)
async def create_export(
    payload: ExportRequest,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> ExportResponse:
    export_service = ExportService(db)
    job = export_service.create_job(
        export_type=payload.format,
        requested_by=payload.requested_by or current_user.username,
        keyword=payload.keyword,
        credit_code=payload.credit_code,
        start_date=payload.start_date,
        end_date=payload.end_date,
        ids=payload.ids,
    )
    record_audit(db, "export_create", current_user.username, f"生成导出任务 {job.job_uid} ({payload.format})")
    db.commit()
    return ExportResponse(
        job_uid=job.job_uid,
        file_name=job.file_name,
        download_url=f"/api/exports/{job.job_uid}/download",
        status=job.status,
    )


@app.get("/api/exports")
async def list_exports(
    page: int = 1,
    page_size: int = 50,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, Any]:
    query = db.query(ExportJob)
    total = query.count()
    items = query.order_by(ExportJob.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [ExportJobRead.model_validate(item).model_dump(mode="json") for item in items],
    }


@app.get("/api/exports/{job_uid}/download")
async def download_export(
    job_uid: str,
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> FileResponse:
    from .models import ExportJob

    job = db.query(ExportJob).filter(ExportJob.job_uid == job_uid).one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="导出任务不存在")
    if job.status != "finished" or not job.file_path:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="导出任务尚未完成")
    file_path = Path(job.file_path)
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="导出文件不存在")
    return FileResponse(path=file_path, filename=job.file_name, media_type="application/octet-stream")


@app.post("/api/validation/company", response_model=ValidationResult)
async def validate_company_payload(payload: dict[str, Any]) -> ValidationResult:
    messages: list[str] = []
    company_name = str(payload.get("company_name", "")).strip()
    credit_code = payload.get("unified_social_credit_code")
    establishment_date = payload.get("establishment_date")
    if not validate_company_name(company_name):
        messages.append("企业名称不能为空且长度不能超过200")
    if credit_code and not validate_credit_code(str(credit_code)):
        messages.append("统一社会信用代码格式不合法")
    if establishment_date and not validate_establishment_date(str(establishment_date)):
        messages.append("成立日期格式不合法")
    preview = {
        "company_name": company_name,
        "unified_social_credit_code": str(credit_code or "").strip().upper() or None,
        "establishment_date": establishment_date,
    }
    return ValidationResult(valid=not messages, messages=messages, preview=preview)


@app.post("/api/validation/site", response_model=ValidationResult)
async def validate_site_payload(payload: dict[str, Any]) -> ValidationResult:
    messages: list[str] = []
    name = str(payload.get("name", "")).strip()
    domain = str(payload.get("domain", "")).strip()
    list_url_template = str(payload.get("list_url_template", "")).strip()
    request_interval = payload.get("request_interval", 1.5)
    list_xpath = str(payload.get("list_xpath", "")).strip()
    if not name:
        messages.append("站点名称不能为空")
    if not domain:
        messages.append("域名不能为空")
    if list_url_template and not validate_url(list_url_template):
        messages.append("列表页 URL 不合法")
    if not validate_request_interval(float(request_interval)):
        messages.append("请求间隔必须在 0.5~60.0 秒之间")
    if list_xpath and not validate_xpath(list_xpath):
        messages.append("XPath 表达式不合法")
    return ValidationResult(valid=not messages, messages=messages, preview=payload)


@app.post("/api/validation/proxy", response_model=ValidationResult)
async def validate_proxy_payload(payload: dict[str, Any]) -> ValidationResult:
    proxy = str(payload.get("proxy", "")).strip()
    if not validate_proxy(proxy):
        return ValidationResult(valid=False, messages=["代理格式应为 IPv4:PORT，例如 192.168.1.1:8080"], preview={"proxy": proxy})
    return ValidationResult(valid=True, messages=[], preview={"proxy": proxy})


@app.websocket("/ws/monitor")
async def monitor_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    try:
        while True:
            with SessionLocal() as db:
                stats = StatsService(db).dashboard(queue_size=task_queue_manager.size())
                payload = {
                    "type": "monitor",
                    "timestamp": utcnow().isoformat(),
                    "stats": {
                        "total_companies": stats["total_companies"],
                        "total_tasks": stats["total_tasks"],
                        "running_tasks": stats["running_tasks"],
                        "failed_tasks": stats["failed_tasks"],
                        "active_proxies": stats["active_proxies"],
                        "success_rate": stats["success_rate"],
                        "queue_size": stats["queue_size"],
                    },
                }
            await websocket.send_json(payload)
            await asyncio.sleep(3)
    except WebSocketDisconnect:
        return
    except Exception:
        try:
            await websocket.close()
        except Exception:
            return


@app.get("/api/seed", response_model=MessageResponse, dependencies=[Depends(require_roles(UserRole.super_admin))])
async def reseed_data(
    db: Session = Depends(get_db),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MessageResponse:
    seed_database(db)
    record_audit(db, "seed_refresh", current_user.username, "重新初始化示例数据")
    db.commit()
    return MessageResponse(message="示例数据已刷新")


@app.get("/api/config")
async def app_config(current_user: AuthenticatedUser = Depends(get_current_user)) -> dict[str, Any]:
    return {
        "app_name": settings.app_name,
        "sample_mode": settings.sample_mode,
        "allow_external_network": settings.allow_external_network,
        "max_export_rows": settings.max_export_rows,
        "current_user": current_user.to_schema().model_dump(mode="json"),
        "demo_site": SAMPLE_SITE_NAME,
    }


@app.exception_handler(CaptchaRequiredError)
async def captcha_exception_handler(_, exc: CaptchaRequiredError):
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"detail": str(exc), "code": "captcha_required"})


def _serialize_site(site: SiteConfig) -> dict[str, Any]:
    return {
        "id": site.id,
        "name": site.name,
        "domain": site.domain,
        "list_url_template": site.list_url_template,
        "detail_url_template": site.detail_url_template,
        "request_interval": site.request_interval,
        "headers_json": loads_json(site.headers_json, default={}),
        "field_mapping_json": loads_json(site.field_mapping_json, default={}),
        "list_xpath": site.list_xpath,
        "detail_xpath": site.detail_xpath,
        "captcha_mode": site.captcha_mode,
        "active": site.active,
        "created_at": site.created_at,
        "updated_at": site.updated_at,
    }


def _get_site_or_404(db: Session, site_id: int) -> SiteConfig:
    site = db.query(SiteConfig).filter(SiteConfig.id == site_id).one_or_none()
    if site is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="站点配置不存在")
    return site


def _get_task_or_404(db: Session, task_uid: str) -> CrawlTask:
    task = db.query(CrawlTask).filter(CrawlTask.task_uid == task_uid).one_or_none()
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="任务不存在")
    return task

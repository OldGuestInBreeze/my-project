from __future__ import annotations

import asyncio
import json
import random
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import quote_plus

import httpx
from lxml import etree, html
from sqlalchemy.orm import Session

from ..config import settings
from ..models import CrawlLog, CrawlTask, SiteConfig, TaskStatus
from ..services.core import dumps_json, make_uid, loads_json, utcnow
from ..services.dedup import upsert_company_record
from ..services.proxy import ProxyPoolService
from ..services.samples import build_sample_html, build_sample_json, get_sample_company

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
]


@dataclass(slots=True)
class CrawlResult:
    ok: bool
    data: dict[str, Any] | None
    status_code: int | None
    error_message: str = ""
    response_text: str = ""
    source_url: str = ""


class CrawlError(RuntimeError):
    pass


class CaptchaRequiredError(CrawlError):
    pass


class CrawlerService:
    def __init__(self, db: Session):
        self.db = db
        self.proxy_service = ProxyPoolService(db)

    async def crawl_task(self, task: CrawlTask) -> dict[str, Any]:
        site = self.db.query(SiteConfig).filter(SiteConfig.id == task.site_id).one_or_none()
        if site is None:
            raise CrawlError(f"站点配置不存在: {task.site_id}")

        company_names = self._expand_company_names(task)
        task.total_items = len(company_names)
        task.completed_items = 0
        task.failed_items = 0
        task.status = TaskStatus.running
        task.started_at = utcnow()
        self.db.add(task)
        self.db.flush()

        successes = 0
        failures = 0
        last_error = ""
        for company_name in company_names:
            try:
                result = await self.crawl_company(site=site, company_name=company_name, task=task)
                if result.ok and result.data:
                    success_result = upsert_company_record(self.db, result.data)
                    successes += 1
                    task.completed_items = successes
                    self._log(
                        task.task_uid,
                        "INFO",
                        f"企业数据抓取成功：{company_name}",
                        url=result.source_url,
                        status_code=result.status_code,
                        extra={"created": success_result.created, "merged": success_result.merged, "reason": success_result.reason},
                    )
                else:
                    raise CrawlError(result.error_message or "抓取失败")
            except CaptchaRequiredError as exc:
                failures += 1
                last_error = str(exc)
                task.failed_items = failures
                self._log(task.task_uid, "WARN", f"检测到验证码：{company_name}", url=site.list_url_template, extra={"error": str(exc)})
            except Exception as exc:  # noqa: BLE001
                failures += 1
                last_error = str(exc)
                task.failed_items = failures
                self._log(task.task_uid, "ERROR", f"抓取失败：{company_name}", url=site.list_url_template, extra={"error": str(exc)})
            finally:
                await asyncio.sleep(max(settings.default_request_interval, site.request_interval))

        task.finished_at = utcnow()
        task.error_message = last_error
        if failures == 0:
            task.status = TaskStatus.completed
        elif successes > 0:
            task.status = TaskStatus.partial_failed
        else:
            task.status = TaskStatus.failed
        self.db.add(task)
        self.db.flush()
        return {
            "task_uid": task.task_uid,
            "site_id": task.site_id,
            "total_items": task.total_items,
            "completed_items": task.completed_items,
            "failed_items": task.failed_items,
            "status": task.status.value,
            "error_message": task.error_message,
        }

    async def crawl_company(self, site: SiteConfig, company_name: str, task: CrawlTask) -> CrawlResult:
        if self._should_use_sample_mode(site):
            sample = get_sample_company(company_name, source_site=site.name)
            html_text = build_sample_html(sample)
            json_text = build_sample_json(sample)
            data = self.extract_fields(site=site, source_text=html_text, source_type="html")
            data.update(sample)
            data.setdefault("source_site", site.name)
            data.setdefault("source_url", sample["source_url"])
            data.setdefault("source_task_uid", task.task_uid)
            data.setdefault("raw_payload", json_text)
            return CrawlResult(ok=True, data=data, status_code=200, response_text=html_text, source_url=sample["source_url"])

        url = self._build_url(site.list_url_template, company_name=company_name, site=site)
        headers = self._build_headers(site)
        proxy = self.proxy_service.pick()
        proxy_url = self.proxy_service.build_proxy_url(proxy) if proxy else None
        timeout = httpx.Timeout(20.0, connect=10.0)
        attempts = 0
        last_error = ""
        while attempts < 3:
            attempts += 1
            delay = random.uniform(0.5, max(0.5, site.request_interval))
            await asyncio.sleep(delay)
            try:
                async with httpx.AsyncClient(follow_redirects=True, timeout=timeout, proxy=proxy_url, headers=headers) as client:
                    response = await client.get(url)
                if response.status_code in {403, 429}:
                    if proxy is not None:
                        self.proxy_service.mark_failure(proxy)
                    raise CrawlError(f"目标站点返回 {response.status_code}")
                if proxy is not None:
                    self.proxy_service.mark_success(proxy)
                text = response.text
                if self._looks_like_captcha(text):
                    raise CaptchaRequiredError("检测到验证码页面，需要 OCR 或人工打码")
                source_type = self._detect_source_type(text, response.headers.get("content-type", ""))
                data = self.extract_fields(site=site, source_text=text, source_type=source_type)
                data.setdefault("company_name", company_name)
                data.setdefault("source_site", site.name)
                data.setdefault("source_url", str(response.url))
                data.setdefault("source_task_uid", task.task_uid)
                data.setdefault("raw_payload", text if len(text) < 50_000 else text[:50_000])
                return CrawlResult(ok=True, data=data, status_code=response.status_code, response_text=text, source_url=str(response.url))
            except CaptchaRequiredError:
                raise
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)
                if proxy is not None:
                    self.proxy_service.mark_failure(proxy)
                if attempts >= 3:
                    break
                await asyncio.sleep(1.0 * attempts)
        return CrawlResult(ok=False, data=None, status_code=None, error_message=last_error, source_url=url)

    def extract_fields(self, site: SiteConfig, source_text: str, source_type: str) -> dict[str, Any]:
        mapping = loads_json(site.field_mapping_json, default={})
        payload: dict[str, Any] = {}
        if source_type == "json" or source_text.lstrip().startswith("{"):
            try:
                source_obj = json.loads(source_text)
            except json.JSONDecodeError:
                source_obj = {}
            for field, selector in mapping.items():
                payload[field] = self._extract_from_json(source_obj, selector)
        else:
            document = html.fromstring(source_text)
            for field, selector in mapping.items():
                payload[field] = self._extract_from_xpath(document, selector)
        if not payload:
            payload = self._extract_default_fields(source_text)
        return {k: v for k, v in payload.items() if v not in (None, "", [], {})}

    def preview(self, source_text: str, source_type: str) -> dict[str, Any]:
        if source_type == "json" or source_text.lstrip().startswith("{"):
            try:
                obj = json.loads(source_text)
            except json.JSONDecodeError:
                obj = {}
            return {"type": "json", "keys": list(obj)[:20], "raw": obj}
        document = html.fromstring(source_text)
        return {
            "type": "html",
            "title": document.xpath("string(//title)")[:200],
            "text": document.text_content()[:1000],
        }

    def _extract_from_xpath(self, document: html.HtmlElement, selector: Any) -> Any:
        if not selector:
            return None
        if isinstance(selector, dict):
            selector = selector.get("xpath") or selector.get("selector")
        try:
            values = document.xpath(str(selector))
        except Exception:
            return None
        if isinstance(values, list):
            if not values:
                return None
            item = values[0]
            if hasattr(item, "text_content"):
                return item.text_content().strip()
            return str(item).strip()
        return str(values).strip() if values is not None else None

    def _extract_from_json(self, source_obj: Any, selector: Any) -> Any:
        if not selector:
            return None
        path = str(selector)
        if path.startswith("$"):
            path = path[2:] if path.startswith("$.") else path[1:]
        parts = [part for part in path.split(".") if part]
        current = source_obj
        for part in parts:
            if isinstance(current, list):
                try:
                    idx = int(part)
                except ValueError:
                    return None
                if idx >= len(current):
                    return None
                current = current[idx]
            elif isinstance(current, dict):
                current = current.get(part)
            else:
                return None
        return current

    def _extract_default_fields(self, source_text: str) -> dict[str, Any]:
        document = html.fromstring(source_text)
        text = document.text_content().strip()
        return {
            "company_name": document.xpath("string(//h1)").strip() or document.xpath("string(//title)").strip() or "未知企业",
            "business_scope": text[:300] if text else None,
        }

    def _expand_company_names(self, task: CrawlTask) -> list[str]:
        if task.company_batch:
            try:
                batch = json.loads(task.company_batch)
            except json.JSONDecodeError:
                batch = []
            expanded = [str(item).strip() for item in batch if str(item).strip()]
            if expanded:
                return expanded
        return [task.company_name]

    def _build_url(self, template: str, *, company_name: str, site: SiteConfig) -> str:
        safe_company = quote_plus(company_name)
        values = {
            "company_name": company_name,
            "keyword": company_name,
            "company": company_name,
            "encoded_company_name": safe_company,
            "site_domain": site.domain,
            "domain": site.domain,
        }
        try:
            return template.format_map(_SafeDict(values))
        except Exception:
            return template.replace("{company_name}", company_name).replace("{keyword}", company_name)

    def _build_headers(self, site: SiteConfig) -> dict[str, str]:
        headers = loads_json(site.headers_json, default={})
        headers = {str(key): str(value) for key, value in headers.items()}
        headers.setdefault("User-Agent", random.choice(USER_AGENTS))
        headers.setdefault("Accept", "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8")
        headers.setdefault("Accept-Language", "zh-CN,zh;q=0.9,en;q=0.8")
        return headers

    def _detect_source_type(self, text: str, content_type: str) -> str:
        if "json" in content_type.lower() or text.lstrip().startswith("{") or text.lstrip().startswith("["):
            return "json"
        return "html"

    def _looks_like_captcha(self, text: str) -> bool:
        keywords = ["验证码", "captcha", "verify", "安全验证", "访问受限"]
        lowered = text.lower()
        return any(keyword in text or keyword in lowered for keyword in keywords)

    def _should_use_sample_mode(self, site: SiteConfig) -> bool:
        return settings.sample_mode or site.domain.endswith("sample.local") or site.domain == "sample.local"

    def _log(
        self,
        task_uid: str,
        level: str,
        message: str,
        *,
        url: str = "",
        status_code: int | None = None,
        extra: dict[str, Any] | None = None,
    ) -> CrawlLog:
        log = CrawlLog(
            task_uid=task_uid,
            level=level,
            message=message,
            url=url,
            status_code=status_code,
            started_at=utcnow(),
            extra_json=dumps_json(extra or {}),
        )
        self.db.add(log)
        self.db.flush()
        return log


class _SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"

from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import CompanyRecord, ProxyPoolItem, SiteConfig
from ..services.auth import ensure_default_users
from ..services.core import dumps_json
from ..services.samples import SAMPLE_COMPANIES, SAMPLE_SITE_DOMAIN, SAMPLE_SITE_MAPPING, SAMPLE_SITE_NAME, synthesize_company


def seed_database(db: Session) -> None:
    ensure_default_users(db)
    _seed_site_configs(db)
    _seed_proxy_pool(db)
    _seed_company_records(db)


def _seed_site_configs(db: Session) -> None:
    site = db.query(SiteConfig).filter(SiteConfig.name == SAMPLE_SITE_NAME).one_or_none()
    if site is None:
        site = SiteConfig(
            name=SAMPLE_SITE_NAME,
            domain=SAMPLE_SITE_DOMAIN,
            list_url_template="https://sample.local/search?keyword={encoded_company_name}",
            detail_url_template="https://sample.local/company/{encoded_company_name}",
            request_interval=1.2,
            headers_json=dumps_json({"Referer": "https://sample.local/"}),
            field_mapping_json=dumps_json(SAMPLE_SITE_MAPPING),
            list_xpath="//ul[@id='results']/li",
            detail_xpath="//table[@id='company-info']",
            captcha_mode="ocr",
            active=True,
        )
        db.add(site)
    db.commit()


def _seed_proxy_pool(db: Session) -> None:
    if db.query(ProxyPoolItem).count() > 0:
        return
    demo_items = [
        ProxyPoolItem(host="192.168.1.10", port=8080, protocol="http", active=True),
        ProxyPoolItem(host="192.168.1.11", port=8080, protocol="http", active=True),
        ProxyPoolItem(host="192.168.1.12", port=1080, protocol="socks5", active=True),
    ]
    db.add_all(demo_items)
    db.commit()


def _seed_company_records(db: Session) -> None:
    if db.query(CompanyRecord).count() > 0:
        return
    for item in SAMPLE_COMPANIES:
        payload = synthesize_company(item["company_name"])
        record = CompanyRecord(
            company_name=payload["company_name"],
            unified_social_credit_code=payload["unified_social_credit_code"],
            legal_representative=payload["legal_representative"],
            registered_capital=payload["registered_capital"],
            establishment_date=payload["establishment_date"],
            registered_address=payload["registered_address"],
            business_scope=payload["business_scope"],
            source_site=SAMPLE_SITE_NAME,
            source_url=payload["source_url"],
            source_task_uid="seed_task",
            latest_payload_json=dumps_json(payload),
            fingerprint=payload["fingerprint"],
        )
        db.add(record)
    db.commit()

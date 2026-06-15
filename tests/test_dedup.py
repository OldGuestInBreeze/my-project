from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.services.dedup import upsert_company_record
from app.services.samples import synthesize_company


def build_session():
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def test_dedup_insert_and_merge() -> None:
    db = build_session()
    payload = synthesize_company("北京星海智联科技有限公司")
    payload.update(
        {
            "business_scope": "技术开发",
            "source_site": "示例站点",
            "source_url": "https://example.com/company/1",
            "source_task_uid": "task_1",
        }
    )
    first = upsert_company_record(db, payload)
    db.commit()
    assert first.created is True
    assert first.record.id is not None

    payload_update = dict(payload)
    payload_update["registered_capital"] = 800.0
    payload_update["business_scope"] = "技术开发、技术服务"
    second = upsert_company_record(db, payload_update)
    db.commit()
    assert second.created is False
    assert second.merged is True
    assert second.record.registered_capital == 800.0
    assert "技术服务" in (second.record.business_scope or "")

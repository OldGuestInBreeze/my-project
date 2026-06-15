from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from ..models import CompanyRecord
from ..utils.validation import normalize_fingerprint, safe_float, validate_credit_code


@dataclass(slots=True)
class DedupResult:
    record: CompanyRecord
    created: bool
    merged: bool
    reason: str


FIELDS_PRIORITY = [
    "company_name",
    "unified_social_credit_code",
    "legal_representative",
    "registered_capital",
    "establishment_date",
    "registered_address",
    "business_scope",
    "source_site",
    "source_url",
    "source_task_uid",
]


def build_fingerprint(payload: dict[str, Any]) -> str:
    return hashlib.sha256(
        normalize_fingerprint(
            payload.get("company_name"),
            payload.get("legal_representative"),
            payload.get("registered_address"),
            payload.get("unified_social_credit_code"),
        ).encode("utf-8")
    ).hexdigest()


def normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(payload)
    if normalized.get("company_name"):
        normalized["company_name"] = str(normalized["company_name"]).strip()
    if normalized.get("unified_social_credit_code"):
        normalized["unified_social_credit_code"] = str(normalized["unified_social_credit_code"]).strip().upper()
        if not validate_credit_code(normalized["unified_social_credit_code"]):
            normalized["unified_social_credit_code"] = None
    if normalized.get("legal_representative"):
        normalized["legal_representative"] = str(normalized["legal_representative"]).strip()
    if normalized.get("registered_address"):
        normalized["registered_address"] = str(normalized["registered_address"]).strip()
    if normalized.get("business_scope"):
        normalized["business_scope"] = str(normalized["business_scope"]).strip()
    normalized["registered_capital"] = safe_float(normalized.get("registered_capital"))
    normalized["fingerprint"] = build_fingerprint(normalized)
    return normalized


def merge_record(record: CompanyRecord, payload: dict[str, Any]) -> bool:
    updated = False
    for field in FIELDS_PRIORITY:
        incoming = payload.get(field)
        if incoming in (None, ""):
            continue
        current = getattr(record, field)
        if current in (None, ""):
            setattr(record, field, incoming)
            updated = True
            continue
        if field == "registered_capital":
            current_value = safe_float(current)
            incoming_value = safe_float(incoming)
            if incoming_value is not None and (current_value is None or incoming_value > current_value):
                setattr(record, field, incoming_value)
                updated = True
            continue
        if field != "company_name" and current != incoming:
            setattr(record, field, incoming)
            updated = True
    existing_payload = json.loads(record.latest_payload_json or "{}")
    merged_payload = {**existing_payload, **payload}
    if merged_payload != existing_payload:
        record.latest_payload_json = json.dumps(merged_payload, ensure_ascii=False)
        updated = True
    return updated


def find_existing_record(db: Session, payload: dict[str, Any]) -> CompanyRecord | None:
    credit_code = payload.get("unified_social_credit_code")
    if credit_code:
        record = (
            db.query(CompanyRecord)
            .filter(CompanyRecord.unified_social_credit_code == credit_code)
            .one_or_none()
        )
        if record is not None:
            return record
    fingerprint = payload.get("fingerprint")
    if fingerprint:
        record = db.query(CompanyRecord).filter(CompanyRecord.fingerprint == fingerprint).one_or_none()
        if record is not None:
            return record
    name = payload.get("company_name")
    if name:
        return (
            db.query(CompanyRecord)
            .filter(CompanyRecord.company_name == name)
            .order_by(CompanyRecord.updated_at.desc())
            .first()
        )
    return None


def upsert_company_record(db: Session, payload: dict[str, Any]) -> DedupResult:
    normalized = normalize_payload(payload)
    existing = find_existing_record(db, normalized)
    if existing is None:
        record = CompanyRecord(
            company_name=normalized.get("company_name") or "",
            unified_social_credit_code=normalized.get("unified_social_credit_code"),
            legal_representative=normalized.get("legal_representative"),
            registered_capital=normalized.get("registered_capital"),
            establishment_date=normalized.get("establishment_date"),
            registered_address=normalized.get("registered_address"),
            business_scope=normalized.get("business_scope"),
            source_site=normalized.get("source_site") or "",
            source_url=normalized.get("source_url") or "",
            source_task_uid=normalized.get("source_task_uid") or "",
            latest_payload_json=json.dumps(normalized, ensure_ascii=False),
            fingerprint=normalized.get("fingerprint") or build_fingerprint(normalized),
        )
        db.add(record)
        db.flush()
        return DedupResult(record=record, created=True, merged=False, reason="inserted")

    merged = merge_record(existing, normalized)
    if not existing.unified_social_credit_code and normalized.get("unified_social_credit_code"):
        existing.unified_social_credit_code = normalized["unified_social_credit_code"]
        merged = True
    if not existing.fingerprint:
        existing.fingerprint = normalized.get("fingerprint") or build_fingerprint(normalized)
        merged = True
    db.flush()
    return DedupResult(record=existing, created=False, merged=merged, reason="merged" if merged else "duplicate")

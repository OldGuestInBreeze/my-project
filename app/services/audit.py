from __future__ import annotations

from sqlalchemy.orm import Session

from ..models import AuditEvent
from ..services.core import utcnow


def record_audit(db: Session, event_type: str, actor: str, detail: str) -> AuditEvent:
    event = AuditEvent(event_type=event_type, actor=actor, detail=detail, created_at=utcnow())
    db.add(event)
    db.flush()
    return event

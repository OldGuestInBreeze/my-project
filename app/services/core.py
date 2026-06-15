from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Any

from fastapi.encoders import jsonable_encoder


def utcnow() -> datetime:
    return datetime.utcnow()


def make_uid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:24]}"


def dumps_json(value: Any) -> str:
    return json.dumps(jsonable_encoder(value), ensure_ascii=False, default=str)


def loads_json(value: str | None, default: Any | None = None) -> Any:
    if not value:
        return {} if default is None else default
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return {} if default is None else default


def clamp(value: int, minimum: int, maximum: int) -> int:
    return max(minimum, min(maximum, value))


def paginate(items: list[Any], page: int, page_size: int) -> dict[str, Any]:
    page = max(page, 1)
    page_size = max(page_size, 1)
    total = len(items)
    start = (page - 1) * page_size
    end = start + page_size
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": items[start:end],
    }

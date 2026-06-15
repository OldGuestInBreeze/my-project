from __future__ import annotations

import random
from datetime import datetime

from sqlalchemy.orm import Session

from ..models import ProxyPoolItem


class ProxyPoolService:
    def __init__(self, db: Session):
        self.db = db

    def list_active(self) -> list[ProxyPoolItem]:
        return (
            self.db.query(ProxyPoolItem)
            .filter(ProxyPoolItem.active.is_(True))
            .order_by(ProxyPoolItem.failure_count.asc(), ProxyPoolItem.created_at.asc())
            .all()
        )

    def pick(self) -> ProxyPoolItem | None:
        active = self.list_active()
        if not active:
            return None
        active.sort(key=lambda item: (item.failure_count, item.created_at, random.random()))
        return active[0]

    def build_proxy_url(self, proxy: ProxyPoolItem) -> str:
        auth = ""
        if proxy.username and proxy.password:
            auth = f"{proxy.username}:{proxy.password}@"
        return f"{proxy.protocol}://{auth}{proxy.host}:{proxy.port}"

    def mark_success(self, proxy: ProxyPoolItem) -> None:
        proxy.failure_count = 0
        proxy.last_checked_at = datetime.utcnow()
        proxy.active = True
        self.db.add(proxy)
        self.db.flush()

    def mark_failure(self, proxy: ProxyPoolItem) -> None:
        proxy.failure_count += 1
        proxy.last_checked_at = datetime.utcnow()
        if proxy.failure_count >= 3:
            proxy.active = False
        self.db.add(proxy)
        self.db.flush()

    def upsert_proxy(
        self,
        *,
        host: str,
        port: int,
        username: str | None = None,
        password: str | None = None,
        protocol: str = "http",
        active: bool = True,
    ) -> ProxyPoolItem:
        existing = (
            self.db.query(ProxyPoolItem)
            .filter(ProxyPoolItem.host == host, ProxyPoolItem.port == port, ProxyPoolItem.protocol == protocol)
            .one_or_none()
        )
        if existing is None:
            existing = ProxyPoolItem(
                host=host,
                port=port,
                username=username,
                password=password,
                protocol=protocol,
                active=active,
            )
        else:
            existing.username = username
            existing.password = password
            existing.protocol = protocol
            existing.active = active
        self.db.add(existing)
        self.db.flush()
        return existing

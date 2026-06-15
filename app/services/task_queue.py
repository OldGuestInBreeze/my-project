from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Optional

from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..models import CrawlTask, TaskStatus
from ..services.crawler import CrawlerService


@dataclass
class TaskQueueManager:
    workers: int = 5
    queue: asyncio.Queue[str] = field(default_factory=asyncio.Queue)
    _worker_tasks: list[asyncio.Task] = field(default_factory=list)
    _started: bool = False
    _stop_event: asyncio.Event | None = None

    async def start(self) -> None:
        if self._started:
            return
        self._stop_event = asyncio.Event()
        self._started = True
        for _ in range(self.workers):
            self._worker_tasks.append(asyncio.create_task(self._worker_loop()))

    async def stop(self) -> None:
        if not self._started:
            return
        assert self._stop_event is not None
        self._stop_event.set()
        for task in self._worker_tasks:
            task.cancel()
        await asyncio.gather(*self._worker_tasks, return_exceptions=True)
        self._worker_tasks.clear()
        self._started = False

    async def enqueue(self, task_uid: str) -> None:
        await self.queue.put(task_uid)

    def size(self) -> int:
        return self.queue.qsize()

    async def _worker_loop(self) -> None:
        assert self._stop_event is not None
        while not self._stop_event.is_set():
            try:
                task_uid = await asyncio.wait_for(self.queue.get(), timeout=0.5)
            except asyncio.TimeoutError:
                continue
            try:
                await self._process_task(task_uid)
            finally:
                self.queue.task_done()

    async def _process_task(self, task_uid: str) -> None:
        db: Session = SessionLocal()
        try:
            task = db.query(CrawlTask).filter(CrawlTask.task_uid == task_uid).one_or_none()
            if task is None:
                return
            if task.status not in {TaskStatus.queued, TaskStatus.failed}:
                return
            crawler = CrawlerService(db)
            try:
                await crawler.crawl_task(task)
                db.commit()
            except Exception:
                db.rollback()
                task.retry_count += 1
                if task.retry_count < task.max_retry:
                    task.status = TaskStatus.queued
                    db.add(task)
                    db.commit()
                    await self.queue.put(task_uid)
                else:
                    task.status = TaskStatus.failed
                    db.add(task)
                    db.commit()
        finally:
            db.close()

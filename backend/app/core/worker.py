"""Background task dispatcher supporting Redis queue and inline synchronous execution."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.core.cache import get_cache
from app.core.logging import get_logger
from app.db.mixins import utcnow

logger = get_logger("nexuserp.worker")


@dataclass
class BackgroundJobRecord:
    job_id: str
    task_name: str
    status: str
    queued_at: datetime
    finished_at: datetime | None = None
    result: Any = None
    error: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)


class BackgroundJobDispatcher:
    """Dispatches named background jobs with Redis persistence or deterministic local execution."""

    def __init__(self) -> None:
        self._handlers: dict[str, Callable[..., Any]] = {}
        self._history: list[BackgroundJobRecord] = []

    def register(self, task_name: str, handler: Callable[..., Any]) -> None:
        self._handlers[task_name] = handler

    def enqueue(self, task_name: str, payload: dict[str, Any] | None = None) -> BackgroundJobRecord:
        job_id = str(uuid.uuid4())
        rec = BackgroundJobRecord(
            job_id=job_id,
            task_name=task_name,
            status="QUEUED",
            queued_at=utcnow(),
            payload=payload or {},
        )
        cache = get_cache()
        cache.set_json(
            f"bgjob:{job_id}",
            {"job_id": job_id, "task_name": task_name, "status": "QUEUED", "payload": rec.payload},
            ttl_seconds=3600,
        )
        handler = self._handlers.get(task_name)
        if handler is not None:
            try:
                rec.status = "RUNNING"
                rec.result = handler(**(payload or {}))
                rec.status = "COMPLETED"
            except Exception as exc:
                rec.status = "FAILED"
                rec.error = str(exc)
                logger.exception("background_job_failed", extra={"extra_data": {"task": task_name}})
            finally:
                rec.finished_at = utcnow()
                cache.set_json(
                    f"bgjob:{job_id}",
                    {"job_id": job_id, "task_name": task_name, "status": rec.status, "error": rec.error},
                    ttl_seconds=3600,
                )
        self._history.append(rec)
        return rec

    def list_recent(self, limit: int = 50) -> list[BackgroundJobRecord]:
        return list(reversed(self._history[-limit:]))


job_dispatcher = BackgroundJobDispatcher()

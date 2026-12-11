"""Regression tests for unknown scheduler job handling."""

from __future__ import annotations

import pytest

from app.core.exceptions import ResourceNotFoundError
from app.core.scheduler import EnterpriseSchedulerRegistry


def test_scheduler_unknown_job_raises_not_found() -> None:
    registry = EnterpriseSchedulerRegistry()
    with pytest.raises(ResourceNotFoundError):
        registry.toggle_job("nonexistent_job", False)

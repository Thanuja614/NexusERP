"""Regression tests for LocalStorageProvider upload size enforcement."""

from __future__ import annotations

import uuid

import pytest

from app.core.exceptions import BusinessRuleViolationError
from app.core.storage import LocalStorageProvider


def test_storage_rejects_oversized_payload(tmp_path) -> None:
    provider = LocalStorageProvider(root_path=tmp_path, max_upload_mb=1)
    oversized = b"x" * (1024 * 1024 + 1)
    with pytest.raises(BusinessRuleViolationError):
        provider.put_bytes(
            organization_id=uuid.uuid4(),
            namespace="docs",
            filename="big.txt",
            content=oversized,
            content_type="text/plain",
        )

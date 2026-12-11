"""Regression tests for LocalStorageProvider security validations."""

from __future__ import annotations

import uuid

import pytest

from app.core.exceptions import BusinessRuleViolationError
from app.core.storage import LocalStorageProvider


def test_storage_rejects_bad_extensions_empty_and_traversal(tmp_path) -> None:
    provider = LocalStorageProvider(root_path=tmp_path, max_upload_mb=1)
    org_id = uuid.uuid4()

    with pytest.raises(BusinessRuleViolationError):
        provider.put_bytes(
            organization_id=org_id,
            namespace="scripts",
            filename="shell.exe",
            content=b"MZ",
            content_type="application/octet-stream",
        )

    with pytest.raises(BusinessRuleViolationError):
        provider.put_bytes(
            organization_id=org_id,
            namespace="docs",
            filename="empty.txt",
            content=b"",
            content_type="text/plain",
        )

    with pytest.raises(BusinessRuleViolationError):
        provider.get_bytes("../../etc/passwd")

"""LocalStorageProvider file upload validation, extension whitelist, size limits, and path traversal tests."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest

from app.core.exceptions import BusinessRuleViolationError, ResourceNotFoundError
from app.core.storage import LocalStorageProvider


def test_file_upload_security_constraints(tmp_path: Path) -> None:
    storage = LocalStorageProvider(root_path=tmp_path, max_upload_mb=1)
    org_id = uuid.uuid4()

    # Empty upload rejected
    with pytest.raises(BusinessRuleViolationError, match="Empty file uploads"):
        storage.put_bytes(
            organization_id=org_id,
            namespace="invoices",
            filename="empty.pdf",
            content=b"",
            content_type="application/pdf",
        )

    # Disallowed script/executable extensions rejected
    for bad_name in ("payload.exe", "shell.sh", "xss.html", "script.js"):
        with pytest.raises(BusinessRuleViolationError, match="not permitted"):
            storage.put_bytes(
                organization_id=org_id,
                namespace="hr",
                filename=bad_name,
                content=b"test",
                content_type="application/octet-stream",
            )

    # Oversized upload rejected (> 1 MB)
    with pytest.raises(BusinessRuleViolationError, match="maximum allowed size"):
        storage.put_bytes(
            organization_id=org_id,
            namespace="docs",
            filename="huge.pdf",
            content=b"A" * (1024 * 1024 + 10),
            content_type="application/pdf",
        )

    # Path traversal key lookup rejected
    with pytest.raises(BusinessRuleViolationError, match="traversal"):
        storage.get_bytes("../../secrets.txt")

    with pytest.raises(ResourceNotFoundError):
        storage.get_bytes(f"{org_id}/docs/missing.pdf")

    # Valid upload succeeds, sanitizes path characters, and preserves SHA-256 integrity
    meta = storage.put_bytes(
        organization_id=org_id,
        namespace="contracts/2026",
        filename="../weird name (signed)!.pdf",
        content=b"%PDF-1.4 enterprise contract payload",
        content_type="application/pdf",
    )
    assert meta.storage_key.startswith(f"{org_id}/")
    assert ".." not in meta.storage_key
    assert storage.get_bytes(meta.storage_key) == b"%PDF-1.4 enterprise contract payload"
    storage.delete(meta.storage_key)
    with pytest.raises(ResourceNotFoundError):
        storage.get_bytes(meta.storage_key)

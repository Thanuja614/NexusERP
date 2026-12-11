"""Regression tests for LocalStorageProvider CRUD lifecycle."""

from __future__ import annotations

import hashlib
import uuid

import pytest

from app.core.exceptions import ResourceNotFoundError
from app.core.storage import LocalStorageProvider


def test_local_storage_put_get_delete(tmp_path) -> None:
    provider = LocalStorageProvider(root_path=tmp_path, max_upload_mb=5)
    org_id = uuid.uuid4()
    data = b"invoice_id,amount\nINV-1,250.00\n"
    meta = provider.put_bytes(
        organization_id=org_id,
        namespace="invoices",
        filename="report.csv",
        content=data,
        content_type="text/csv",
    )
    assert meta.size_bytes == len(data)
    assert meta.sha256 == hashlib.sha256(data).hexdigest()
    assert provider.get_bytes(meta.storage_key) == data

    provider.delete(meta.storage_key)
    with pytest.raises(ResourceNotFoundError):
        provider.get_bytes(meta.storage_key)

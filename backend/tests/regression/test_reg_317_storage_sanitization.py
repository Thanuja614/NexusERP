"""Regression tests for storage filename sanitization."""

from __future__ import annotations

import uuid

from app.core.storage import LocalStorageProvider


def test_storage_sanitizes_unsafe_chars_in_filename(tmp_path) -> None:
    provider = LocalStorageProvider(root_path=tmp_path, max_upload_mb=2)
    meta = provider.put_bytes(
        organization_id=uuid.uuid4(),
        namespace="reports/2026",
        filename="my report (final)!.pdf",
        content=b"%PDF-1.4 sample",
        content_type="application/pdf",
    )
    assert " " not in meta.original_filename
    assert meta.original_filename.endswith(".pdf")

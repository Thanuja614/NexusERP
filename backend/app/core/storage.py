"""Configurable file storage abstraction with security validation and integrity hashing."""

from __future__ import annotations

import hashlib
import re
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from app.core.config import Settings, get_settings
from app.core.exceptions import BusinessRuleViolationError, ResourceNotFoundError

ALLOWED_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".pdf",
        ".png",
        ".jpg",
        ".jpeg",
        ".webp",
        ".csv",
        ".xlsx",
        ".xls",
        ".txt",
        ".json",
        ".doc",
        ".docx",
    }
)

SAFE_NAME_RE = re.compile(r"[^a-zA-Z0-9._-]+")


@dataclass(frozen=True)
class StoredObjectMetadata:
    """Metadata returned upon storing a file safely."""

    storage_key: str
    original_filename: str
    content_type: str
    size_bytes: int
    sha256: str


class StorageProvider(ABC):
    """Abstract storage provider supporting local disk and future cloud backends."""

    @abstractmethod
    def put_bytes(
        self,
        *,
        organization_id: uuid.UUID,
        namespace: str,
        filename: str,
        content: bytes,
        content_type: str,
    ) -> StoredObjectMetadata:
        """Validate and persist binary content under a tenant-scoped namespace."""

    @abstractmethod
    def get_bytes(self, storage_key: str) -> bytes:
        """Retrieve raw file bytes for an authorized storage key."""

    @abstractmethod
    def delete(self, storage_key: str) -> None:
        """Delete a stored object if it exists."""


class LocalStorageProvider(StorageProvider):
    """Filesystem storage backend with traversal protection and size/extension checks."""

    def __init__(self, root_path: Path, max_upload_mb: int = 25) -> None:
        self.root_path = root_path.resolve()
        self.max_bytes = max_upload_mb * 1024 * 1024
        self.root_path.mkdir(parents=True, exist_ok=True)

    def _sanitize_filename(self, filename: str) -> str:
        base = Path(filename).name.strip()
        if not base:
            raise BusinessRuleViolationError("Uploaded filename cannot be empty.")
        ext = Path(base).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise BusinessRuleViolationError(
                f"File extension '{ext}' is not permitted for upload.",
                metadata={"allowed_extensions": sorted(ALLOWED_EXTENSIONS)},
            )
        return SAFE_NAME_RE.sub("_", base)

    def _resolve_safe_path(self, relative_key: str) -> Path:
        candidate = (self.root_path / relative_key).resolve()
        if not str(candidate).startswith(str(self.root_path)):
            raise BusinessRuleViolationError("Invalid storage key path traversal rejected.")
        return candidate

    def put_bytes(
        self,
        *,
        organization_id: uuid.UUID,
        namespace: str,
        filename: str,
        content: bytes,
        content_type: str,
    ) -> StoredObjectMetadata:
        if len(content) == 0:
            raise BusinessRuleViolationError("Empty file uploads are not permitted.")
        if len(content) > self.max_bytes:
            raise BusinessRuleViolationError(
                f"File exceeds maximum allowed size of {self.max_bytes // (1024 * 1024)} MB."
            )
        safe_name = self._sanitize_filename(filename)
        clean_ns = SAFE_NAME_RE.sub("_", namespace.strip("/")) or "general"
        unique_name = f"{uuid.uuid4().hex}_{safe_name}"
        storage_key = f"{organization_id}/{clean_ns}/{unique_name}"
        target = self._resolve_safe_path(storage_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        digest = hashlib.sha256(content).hexdigest()
        return StoredObjectMetadata(
            storage_key=storage_key,
            original_filename=safe_name,
            content_type=content_type or "application/octet-stream",
            size_bytes=len(content),
            sha256=digest,
        )

    def get_bytes(self, storage_key: str) -> bytes:
        target = self._resolve_safe_path(storage_key)
        if not target.is_file():
            raise ResourceNotFoundError(f"Stored file '{storage_key}' was not found.")
        return target.read_bytes()

    def delete(self, storage_key: str) -> None:
        target = self._resolve_safe_path(storage_key)
        if target.is_file():
            target.unlink()


def get_storage_provider(settings: Settings | None = None) -> StorageProvider:
    """Factory returning the configured storage provider."""
    cfg = settings or get_settings()
    return LocalStorageProvider(root_path=cfg.storage_root, max_upload_mb=cfg.MAX_UPLOAD_SIZE_MB)

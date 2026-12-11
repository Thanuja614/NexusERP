"""Regression tests for Settings configuration and production secret guard."""

from __future__ import annotations

import pytest

from app.core.config import Settings


def test_settings_sqlite_and_prod_secret_guard() -> None:
    dev_cfg = Settings()
    assert dev_cfg.is_sqlite is True
    assert dev_cfg.APP_NAME == "NexusERP"

    with pytest.raises(ValueError):
        Settings(APP_ENV="production", SECRET_KEY="dev-only-insecure-key-change-before-production-deployment-64chars")

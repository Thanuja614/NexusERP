"""Regression tests for IAM permission catalog integrity."""

from __future__ import annotations

from app.modules.iam.permissions import DEFAULT_ROLE_DEFINITIONS, PERMISSION_CATALOG


def test_permission_catalog_and_role_integrity() -> None:
    codes = [p.code for p in PERMISSION_CATALOG]
    assert len(codes) == len(set(codes))
    assert len(codes) >= 35

    catalog_set = set(codes)
    for role_code, (role_name, perms) in DEFAULT_ROLE_DEFINITIONS.items():
        assert role_code
        assert role_name
        assert set(perms) <= catalog_set

"""Regression tests for TenantContext organization isolation."""

from __future__ import annotations

import uuid

import pytest

from app.core.exceptions import TenantIsolationError
from app.core.tenancy import TenantContext


def test_tenant_same_org_and_cross_org_guard() -> None:
    org_a = uuid.uuid4()
    org_b = uuid.uuid4()
    ctx = TenantContext(organization_id=org_a, user_id=uuid.uuid4())
    ctx.assert_same_organization(org_a)

    with pytest.raises(TenantIsolationError) as exc:
        ctx.assert_same_organization(org_b)
    assert exc.value.status_code == 403
    assert exc.value.error_code == "TENANT_ISOLATION_VIOLATION"


def test_super_admin_bypasses_org_check() -> None:
    ctx = TenantContext(organization_id=uuid.uuid4(), user_id=uuid.uuid4(), is_super_admin=True)
    ctx.assert_same_organization(uuid.uuid4())

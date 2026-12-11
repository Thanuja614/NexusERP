"""Regression tests for TenantContext company-level isolation."""

from __future__ import annotations

import uuid

import pytest

from app.core.exceptions import TenantIsolationError
from app.core.tenancy import TenantContext


def test_company_isolation_and_passthrough() -> None:
    org_id = uuid.uuid4()
    comp_a = uuid.uuid4()
    comp_b = uuid.uuid4()
    pinned = TenantContext(organization_id=org_id, user_id=uuid.uuid4(), company_id=comp_a)
    pinned.assert_company_access(comp_a)
    pinned.assert_company_access(None)

    with pytest.raises(TenantIsolationError):
        pinned.assert_company_access(comp_b)

    unpinned = TenantContext(organization_id=org_id, user_id=uuid.uuid4(), company_id=None)
    unpinned.assert_company_access(comp_b)

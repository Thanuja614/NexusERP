"""Regression tests for default role permission matrices."""

from __future__ import annotations

from app.modules.iam.permissions import DEFAULT_ROLE_DEFINITIONS, PERMISSION_CATALOG


def test_org_admin_has_all_permissions_and_finance_is_scoped() -> None:
    all_codes = {p.code for p in PERMISSION_CATALOG}
    _, org_admin_perms = DEFAULT_ROLE_DEFINITIONS["ORG_ADMIN"]
    assert set(org_admin_perms) == all_codes

    _, fin_perms = DEFAULT_ROLE_DEFINITIONS["FINANCE_CONTROLLER"]
    assert "finance.journal:post" in fin_perms
    assert "iam.role:manage" not in fin_perms

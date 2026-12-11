"""Phase 1 tests: Organization hierarchy, multi-tenancy isolation, fiscal periods, FX, and storage."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.exceptions import BusinessRuleViolationError, TenantIsolationError
from app.core.storage import LocalStorageProvider
from app.core.tenancy import TenantContext
from app.db.repository import TenantBaseRepository
from app.db.seed import seed_phase1_sample_enterprise
from app.modules.organization.fx_fiscal_service import FiscalAndCurrencyService
from app.modules.organization.models import Company
from tests.conftest import register_and_login


def test_organization_hierarchy_companies_and_branches(client: TestClient) -> None:
    ctx = register_and_login(client, org_code="GLOBEX", username="globex_admin")
    headers = ctx["headers"]

    sub_res = client.post(
        "/api/v1/organizations/companies",
        headers=headers,
        json={
            "code": "GLX-EU",
            "name": "Globex Europe GmbH",
            "legal_name": "Globex Europe GmbH",
            "base_currency": "EUR",
            "country_code": "DE",
        },
    )
    assert sub_res.status_code == 201
    eu_company_id = sub_res.json()["id"]

    br_res = client.post(
        "/api/v1/organizations/branches",
        headers=headers,
        json={
            "company_id": eu_company_id,
            "code": "BER-01",
            "name": "Berlin Engineering Hub",
            "branch_type": "OFFICE",
            "country_code": "DE",
        },
    )
    assert br_res.status_code == 201

    bu_res = client.post(
        "/api/v1/organizations/business-units",
        headers=headers,
        json={"code": "BU-ENG", "name": "Engineering", "cost_center_code": "CC-900"},
    )
    assert bu_res.status_code == 201

    dept_res = client.post(
        "/api/v1/organizations/departments",
        headers=headers,
        json={
            "code": "RND",
            "name": "Research & Development",
            "company_id": eu_company_id,
            "branch_id": br_res.json()["id"],
            "business_unit_id": bu_res.json()["id"],
        },
    )
    assert dept_res.status_code == 201

    tree = client.get("/api/v1/organizations/hierarchy", headers=headers)
    assert tree.status_code == 200
    data = tree.json()
    assert len(data["companies"]) == 2
    eu_node = next(c for c in data["companies"] if c["code"] == "GLX-EU")
    assert eu_node["branches"][0]["departments"][0]["code"] == "RND"


def test_cross_organization_tenant_isolation(db_session: Session, client: TestClient) -> None:
    ctx_a = register_and_login(client, org_code="ORGA", username="admin_a", email="a@orga.example.com")
    ctx_b = register_and_login(client, org_code="ORGB", username="admin_b", email="b@orgb.example.com")

    company_b_id = ctx_b["org_data"]["company"]["id"]
    tenant_a = TenantContext(
        organization_id=ctx_a["token_data"]["organization_id"],
        user_id=ctx_a["token_data"]["user_id"],
    )
    import uuid

    tenant_a_uuid = TenantContext(
        organization_id=uuid.UUID(ctx_a["token_data"]["organization_id"]),
        user_id=uuid.UUID(ctx_a["token_data"]["user_id"]),
    )
    repo = TenantBaseRepository(db_session, Company, tenant_a_uuid)
    try:
        repo.get_by_id(uuid.UUID(company_b_id))
        raise AssertionError("Expected TenantIsolationError when org A accesses org B company")
    except TenantIsolationError:
        pass
    assert tenant_a.organization_id != ctx_b["token_data"]["organization_id"]


def test_fiscal_periods_period_locking_and_fx_conversion(client: TestClient, db_session: Session) -> None:
    ctx = register_and_login(client, org_code="FXORG", username="fx_admin")
    headers = ctx["headers"]
    company_id = ctx["org_data"]["company"]["id"]

    fy_list = client.get("/api/v1/organizations/fiscal-years", headers=headers)
    assert fy_list.status_code == 200
    assert len(fy_list.json()[0]["periods"]) == 12
    jan_period = fy_list.json()[0]["periods"][0]

    lock_res = client.patch(
        f"/api/v1/organizations/accounting-periods/{jan_period['id']}/status",
        headers=headers,
        params={"status_value": "LOCKED"},
    )
    assert lock_res.status_code == 200
    assert lock_res.json()["status"] == "LOCKED"

    import uuid

    try:
        FiscalAndCurrencyService(db_session).assert_posting_date_open(
            uuid.UUID(ctx["token_data"]["organization_id"]),
            uuid.UUID(company_id),
            date.fromisoformat(jan_period["start_date"]),
        )
        raise AssertionError("Locked accounting period must reject postings")
    except BusinessRuleViolationError:
        pass

    rate_res = client.post(
        "/api/v1/organizations/currency-rates",
        headers=headers,
        json={
            "from_currency": "EUR",
            "to_currency": "USD",
            "rate": "1.10000000",
            "effective_date": "2026-01-15",
        },
    )
    assert rate_res.status_code == 201

    conv_direct = client.get(
        "/api/v1/organizations/currency-convert",
        headers=headers,
        params={"amount": "100.00", "from_currency": "EUR", "to_currency": "USD", "as_of_date": "2026-02-01"},
    )
    assert conv_direct.status_code == 200
    assert Decimal(conv_direct.json()["converted_amount"]) == Decimal("110.00")

    conv_inverse = client.get(
        "/api/v1/organizations/currency-convert",
        headers=headers,
        params={"amount": "110.00", "from_currency": "USD", "to_currency": "EUR", "as_of_date": "2026-02-01"},
    )
    assert conv_inverse.status_code == 200
    assert Decimal(conv_inverse.json()["converted_amount"]) == Decimal("100.00")


def test_local_storage_security_and_sample_seeder(tmp_path, db_session: Session, client: TestClient) -> None:
    provider = LocalStorageProvider(tmp_path)
    import uuid

    org_id = uuid.uuid4()
    meta = provider.put_bytes(
        organization_id=org_id,
        namespace="invoices",
        filename="../evil_invoice.pdf",
        content=b"%PDF-1.4 sample content",
        content_type="application/pdf",
    )
    assert ".." not in meta.storage_key
    assert provider.get_bytes(meta.storage_key) == b"%PDF-1.4 sample content"

    try:
        provider.put_bytes(
            organization_id=org_id,
            namespace="invoices",
            filename="payload.exe",
            content=b"MZ",
            content_type="application/octet-stream",
        )
        raise AssertionError("Executable uploads must be rejected")
    except BusinessRuleViolationError:
        pass

    seed_res = seed_phase1_sample_enterprise(db_session)
    assert seed_res["status"] == "seeded"
    assert seed_phase1_sample_enterprise(db_session)["status"] == "already_seeded"

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["database"] == "connected"

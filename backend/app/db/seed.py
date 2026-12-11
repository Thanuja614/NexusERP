"""Realistic enterprise sample data seeder explicitly tagged with is_sample_data=True."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.tenancy import TenantContext
from app.modules.iam.schemas import UserCreateRequest
from app.modules.iam.service import IAMService
from app.modules.organization.models import Organization
from app.modules.organization.schemas import (
    BranchCreateRequest,
    BusinessUnitCreateRequest,
    CompanyCreateRequest,
    CurrencyRateCreateRequest,
    DepartmentCreateRequest,
    OrganizationRegisterRequest,
)
from app.modules.organization.service import OrganizationService


def seed_phase1_sample_enterprise(db: Session) -> dict[str, Any]:
    """Idempotently seed Meridian Global Holdings sample enterprise (is_sample_data=True)."""
    existing = db.scalar(
        select(Organization).where(Organization.code == "MERIDIAN", Organization.is_deleted.is_(False))
    )
    if existing is not None:
        return {"status": "already_seeded", "organization_id": str(existing.id)}

    org_svc = OrganizationService(db)
    bootstrap = org_svc.register_organization(
        OrganizationRegisterRequest(
            code="MERIDIAN",
            name="Meridian Global Holdings",
            legal_name="Meridian Global Holdings Inc.",
            industry="Industrial Manufacturing & Distribution",
            default_currency="USD",
            timezone="America/New_York",
            locale="en-US",
            admin_email="admin@meridian-sample.local",
            admin_username="meridian_admin",
            admin_full_name="Elena Vance (Sample Admin)",
            admin_password="SamplePassword123!",
            primary_company_name="Meridian North America Corp",
            primary_company_code="MNA",
        ),
        is_sample_data=True,
    )
    org = bootstrap["organization"]
    mna_company = bootstrap["company"]
    hq_branch = bootstrap["hq_branch"]

    tenant = TenantContext(
        organization_id=org.id,
        user_id=bootstrap["admin_user"].id,
        company_id=mna_company.id,
        branch_id=hq_branch.id,
        is_super_admin=True,
    )

    eu_company = org_svc.create_company(
        tenant,
        CompanyCreateRequest(
            code="MEU",
            name="Meridian Europe GmbH",
            legal_name="Meridian Europe GmbH",
            base_currency="EUR",
            country_code="DE",
            timezone="Europe/Berlin",
            city="Munich",
            tax_id="DE-812994321",
        ),
        is_sample_data=True,
    )
    plant_branch = org_svc.create_branch(
        tenant,
        BranchCreateRequest(
            company_id=mna_company.id,
            code="PLT-OH",
            name="Columbus Assembly Plant",
            branch_type="PLANT",
            city="Columbus",
            country_code="US",
            timezone="America/New_York",
        ),
        is_sample_data=True,
    )
    eu_branch = org_svc.create_branch(
        tenant,
        BranchCreateRequest(
            company_id=eu_company.id,
            code="MUC-01",
            name="Munich Distribution Hub",
            branch_type="WAREHOUSE",
            city="Munich",
            country_code="DE",
            timezone="Europe/Berlin",
            is_headquarters=True,
        ),
        is_sample_data=True,
    )

    bu_mfg = org_svc.create_business_unit(
        tenant,
        BusinessUnitCreateRequest(
            code="BU-MFG",
            name="Precision Manufacturing",
            company_id=mna_company.id,
            cost_center_code="CC-100",
        ),
        is_sample_data=True,
    )
    bu_comm = org_svc.create_business_unit(
        tenant,
        BusinessUnitCreateRequest(
            code="BU-COMM",
            name="Commercial Operations",
            company_id=mna_company.id,
            cost_center_code="CC-200",
        ),
        is_sample_data=True,
    )

    for dept_req in (
        DepartmentCreateRequest(
            code="FIN",
            name="Corporate Finance & Accounting",
            company_id=mna_company.id,
            branch_id=hq_branch.id,
            business_unit_id=bu_comm.id,
            cost_center_code="CC-FIN",
        ),
        DepartmentCreateRequest(
            code="HRM",
            name="People & Talent Operations",
            company_id=mna_company.id,
            branch_id=hq_branch.id,
            business_unit_id=bu_comm.id,
            cost_center_code="CC-HRM",
        ),
        DepartmentCreateRequest(
            code="SCM",
            name="Supply Chain & Warehousing",
            company_id=mna_company.id,
            branch_id=plant_branch.id,
            business_unit_id=bu_mfg.id,
            cost_center_code="CC-SCM",
        ),
        DepartmentCreateRequest(
            code="PROD",
            name="Production & Quality",
            company_id=mna_company.id,
            branch_id=plant_branch.id,
            business_unit_id=bu_mfg.id,
            cost_center_code="CC-PROD",
        ),
    ):
        org_svc.create_department(tenant, dept_req, is_sample_data=True)

    from app.modules.organization.fx_fiscal_service import FiscalAndCurrencyService

    fx_svc = FiscalAndCurrencyService(db)
    for from_c, to_c, rate_val in (
        ("EUR", "USD", Decimal("1.0850")),
        ("GBP", "USD", Decimal("1.2650")),
        ("INR", "USD", Decimal("0.0119")),
    ):
        fx_svc.upsert_currency_rate(
            tenant,
            CurrencyRateCreateRequest(
                from_currency=from_c,
                to_currency=to_c,
                rate=rate_val,
                effective_date=date.today(),
                source="SAMPLE_SEED",
            ),
            is_sample_data=True,
        )

    iam = IAMService(db)
    for uname, email, fname, role in (
        ("cfo_marcus", "marcus.chen@meridian-sample.local", "Marcus Chen (Sample CFO)", "FINANCE_CONTROLLER"),
        ("hr_priya", "priya.nair@meridian-sample.local", "Priya Nair (Sample HR)", "HR_MANAGER"),
        ("inv_david", "david.ross@meridian-sample.local", "David Ross (Sample SCM)", "INVENTORY_MANAGER"),
        ("sales_sofia", "sofia.lopez@meridian-sample.local", "Sofia Lopez (Sample Sales)", "SALES_MANAGER"),
    ):
        iam.create_user(
            tenant,
            UserCreateRequest(
                email=email,
                username=uname,
                full_name=fname,
                password="SamplePassword123!",
                company_id=mna_company.id,
                default_branch_id=hq_branch.id,
                role_codes=[role],
            ),
            is_sample_data=True,
        )

    db.flush()
    return {
        "status": "seeded",
        "organization_id": str(org.id),
        "companies": [str(mna_company.id), str(eu_company.id)],
        "branches": [str(hq_branch.id), str(plant_branch.id), str(eu_branch.id)],
    }

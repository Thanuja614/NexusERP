"""Organization, Company, Branch, Department, Hierarchy, and Configuration services."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.core.tenancy import TenantContext
from app.modules.iam.schemas import UserCreateRequest
from app.modules.iam.service import IAMService
from app.modules.organization.fx_fiscal_service import FiscalAndCurrencyService
from app.modules.organization.models import (
    Branch,
    BusinessUnit,
    Company,
    Department,
    EnterpriseConfigEntry,
    Organization,
)
from app.modules.organization.schemas import (
    BranchCreateRequest,
    BusinessUnitCreateRequest,
    CompanyCreateRequest,
    ConfigUpsertRequest,
    DepartmentCreateRequest,
    FiscalYearCreateRequest,
    OrganizationRegisterRequest,
    OrganizationUpdateRequest,
)


class OrganizationService:
    """Manages multi-tenant organization registration, company hierarchy, and settings."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def register_organization(
        self, payload: OrganizationRegisterRequest, *, is_sample_data: bool = False
    ) -> dict[str, Any]:
        """Bootstrap a new tenant Organization, default Company, HQ Branch, Fiscal Year, RBAC roles, and Admin user."""
        code_norm = payload.code.strip().upper()
        dup = self.db.scalar(
            select(Organization).where(Organization.code == code_norm, Organization.is_deleted.is_(False))
        )
        if dup is not None:
            raise ConflictError(f"Organization code '{code_norm}' is already registered.")

        org = Organization(
            code=code_norm,
            name=payload.name.strip(),
            legal_name=payload.legal_name.strip(),
            industry=payload.industry,
            default_currency=payload.default_currency.upper(),
            timezone=payload.timezone,
            locale=payload.locale,
            is_sample_data=is_sample_data,
        )
        self.db.add(org)
        self.db.flush()

        company = Company(
            organization_id=org.id,
            code=payload.primary_company_code.strip().upper(),
            name=payload.primary_company_name or payload.name.strip(),
            legal_name=payload.legal_name.strip(),
            base_currency=payload.default_currency.upper(),
            timezone=payload.timezone,
            is_sample_data=is_sample_data,
        )
        self.db.add(company)
        self.db.flush()

        hq_branch = Branch(
            organization_id=org.id,
            company_id=company.id,
            code="HQ-01",
            name=f"{company.name} Headquarters",
            branch_type="HEADQUARTERS",
            timezone=payload.timezone,
            is_headquarters=True,
            is_sample_data=is_sample_data,
        )
        self.db.add(hq_branch)
        self.db.flush()

        iam = IAMService(self.db)
        iam.seed_default_roles_for_org(org.id)
        bootstrap_tenant = TenantContext(
            organization_id=org.id,
            user_id=uuid.UUID(int=0),
            company_id=company.id,
            branch_id=hq_branch.id,
            is_super_admin=True,
        )
        admin_user = iam.create_user(
            bootstrap_tenant,
            UserCreateRequest(
                email=payload.admin_email,
                username=payload.admin_username,
                full_name=payload.admin_full_name,
                password=payload.admin_password,
                company_id=company.id,
                default_branch_id=hq_branch.id,
                role_codes=["ORG_ADMIN"],
            ),
            is_sample_data=is_sample_data,
        )
        current_year = date.today().year
        FiscalAndCurrencyService(self.db).create_fiscal_year(
            bootstrap_tenant,
            FiscalYearCreateRequest(
                company_id=company.id,
                code=f"FY{current_year}",
                name=f"Fiscal Year {current_year}",
                start_date=date(current_year, 1, 1),
                end_date=date(current_year, 12, 31),
                generate_monthly_periods=True,
            ),
            is_sample_data=is_sample_data,
        )
        self.db.flush()
        return {
            "organization": org,
            "company": company,
            "hq_branch": hq_branch,
            "admin_user": admin_user,
        }

    def get_organization(self, tenant: TenantContext) -> Organization:
        org = self.db.get(Organization, tenant.organization_id)
        if org is None or org.is_deleted:
            raise ResourceNotFoundError("Organization not found.")
        return org

    def update_organization(
        self, tenant: TenantContext, payload: OrganizationUpdateRequest
    ) -> Organization:
        org = self.get_organization(tenant)
        for field in ("name", "legal_name", "industry", "default_currency", "timezone", "locale", "settings_json"):
            val = getattr(payload, field)
            if val is not None:
                setattr(org, field, val.upper() if field == "default_currency" else val)
        org.updated_by = tenant.user_id
        self.db.flush()
        return org

    def create_company(
        self, tenant: TenantContext, payload: CompanyCreateRequest, *, is_sample_data: bool = False
    ) -> Company:
        code_norm = payload.code.strip().upper()
        dup = self.db.scalar(
            select(Company).where(
                Company.organization_id == tenant.organization_id,
                Company.code == code_norm,
                Company.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Company code '{code_norm}' already exists.")
        company = Company(
            organization_id=tenant.organization_id,
            code=code_norm,
            name=payload.name.strip(),
            legal_name=payload.legal_name.strip(),
            tax_id=payload.tax_id,
            registration_number=payload.registration_number,
            base_currency=payload.base_currency.upper(),
            country_code=payload.country_code.upper(),
            timezone=payload.timezone,
            date_format=payload.date_format,
            address_line1=payload.address_line1,
            city=payload.city,
            state=payload.state,
            postal_code=payload.postal_code,
            phone=payload.phone,
            email=payload.email,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(company)
        self.db.flush()
        return company

    def create_branch(
        self, tenant: TenantContext, payload: BranchCreateRequest, *, is_sample_data: bool = False
    ) -> Branch:
        company = self.db.get(Company, payload.company_id)
        if company is None or company.is_deleted:
            raise ResourceNotFoundError("Company not found.")
        tenant.assert_same_organization(company.organization_id)
        code_norm = payload.code.strip().upper()
        dup = self.db.scalar(
            select(Branch).where(
                Branch.organization_id == tenant.organization_id,
                Branch.code == code_norm,
                Branch.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Branch code '{code_norm}' already exists.")
        branch = Branch(
            organization_id=tenant.organization_id,
            company_id=company.id,
            code=code_norm,
            name=payload.name.strip(),
            branch_type=payload.branch_type.upper(),
            address_line1=payload.address_line1,
            city=payload.city,
            country_code=payload.country_code.upper(),
            timezone=payload.timezone,
            is_headquarters=payload.is_headquarters,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(branch)
        self.db.flush()
        return branch

    def create_business_unit(
        self, tenant: TenantContext, payload: BusinessUnitCreateRequest, *, is_sample_data: bool = False
    ) -> BusinessUnit:
        code_norm = payload.code.strip().upper()
        dup = self.db.scalar(
            select(BusinessUnit).where(
                BusinessUnit.organization_id == tenant.organization_id,
                BusinessUnit.code == code_norm,
                BusinessUnit.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Business unit '{code_norm}' already exists.")
        unit = BusinessUnit(
            organization_id=tenant.organization_id,
            company_id=payload.company_id or tenant.company_id,
            code=code_norm,
            name=payload.name.strip(),
            parent_unit_id=payload.parent_unit_id,
            head_user_id=payload.head_user_id,
            cost_center_code=payload.cost_center_code,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(unit)
        self.db.flush()
        return unit

    def create_department(
        self, tenant: TenantContext, payload: DepartmentCreateRequest, *, is_sample_data: bool = False
    ) -> Department:
        code_norm = payload.code.strip().upper()
        dup = self.db.scalar(
            select(Department).where(
                Department.organization_id == tenant.organization_id,
                Department.code == code_norm,
                Department.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Department '{code_norm}' already exists.")
        dept = Department(
            organization_id=tenant.organization_id,
            company_id=payload.company_id or tenant.company_id,
            branch_id=payload.branch_id,
            business_unit_id=payload.business_unit_id,
            parent_department_id=payload.parent_department_id,
            manager_user_id=payload.manager_user_id,
            code=code_norm,
            name=payload.name.strip(),
            cost_center_code=payload.cost_center_code,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(dept)
        self.db.flush()
        return dept

    def get_hierarchy_tree(self, tenant: TenantContext) -> dict[str, Any]:
        """Build complete multi-company -> branch -> department hierarchy payload."""
        org = self.get_organization(tenant)
        companies = list(
            self.db.scalars(
                select(Company)
                .where(Company.organization_id == org.id, Company.is_deleted.is_(False))
                .order_by(Company.code)
            ).all()
        )
        branches = list(
            self.db.scalars(
                select(Branch)
                .where(Branch.organization_id == org.id, Branch.is_deleted.is_(False))
                .order_by(Branch.code)
            ).all()
        )
        business_units = list(
            self.db.scalars(
                select(BusinessUnit)
                .where(BusinessUnit.organization_id == org.id, BusinessUnit.is_deleted.is_(False))
                .order_by(BusinessUnit.code)
            ).all()
        )
        departments = list(
            self.db.scalars(
                select(Department)
                .where(Department.organization_id == org.id, Department.is_deleted.is_(False))
                .order_by(Department.code)
            ).all()
        )
        return {
            "organization": {"id": str(org.id), "code": org.code, "name": org.name},
            "companies": [
                {
                    "id": str(c.id),
                    "code": c.code,
                    "name": c.name,
                    "base_currency": c.base_currency,
                    "branches": [
                        {
                            "id": str(b.id),
                            "code": b.code,
                            "name": b.name,
                            "branch_type": b.branch_type,
                            "is_headquarters": b.is_headquarters,
                            "departments": [
                                {"id": str(d.id), "code": d.code, "name": d.name}
                                for d in departments
                                if d.branch_id == b.id
                            ],
                        }
                        for b in branches
                        if b.company_id == c.id
                    ],
                }
                for c in companies
            ],
            "business_units": [
                {"id": str(bu.id), "code": bu.code, "name": bu.name, "cost_center_code": bu.cost_center_code}
                for bu in business_units
            ],
        }

    def upsert_config(self, tenant: TenantContext, payload: ConfigUpsertRequest) -> EnterpriseConfigEntry:
        entry = self.db.scalar(
            select(EnterpriseConfigEntry).where(
                EnterpriseConfigEntry.organization_id == tenant.organization_id,
                EnterpriseConfigEntry.company_id == payload.company_id,
                EnterpriseConfigEntry.namespace == payload.namespace,
                EnterpriseConfigEntry.config_key == payload.config_key,
            )
        )
        if entry is None:
            entry = EnterpriseConfigEntry(
                organization_id=tenant.organization_id,
                company_id=payload.company_id,
                namespace=payload.namespace,
                config_key=payload.config_key,
                value_json=payload.value_json,
                description=payload.description,
            )
            self.db.add(entry)
        else:
            entry.value_json = payload.value_json
            entry.description = payload.description
        self.db.flush()
        return entry

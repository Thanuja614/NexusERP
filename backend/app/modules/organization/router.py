"""Organization, Company, and Branch REST API endpoints."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.tenancy import TenantContext
from app.db.session import get_db
from app.modules.iam.dependencies import get_current_tenant, require_permissions
from app.modules.organization.models import Branch, Company
from app.modules.organization.schemas import (
    BranchCreateRequest,
    BranchResponse,
    CompanyCreateRequest,
    CompanyResponse,
    OrganizationRegisterRequest,
    OrganizationResponse,
    OrganizationUpdateRequest,
)
from app.modules.organization.service import OrganizationService

router = APIRouter(prefix="/organizations", tags=["Organizations & Companies"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_organization(
    payload: OrganizationRegisterRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Public tenant onboarding endpoint creating an organization, HQ company, branch, and admin user."""
    res = OrganizationService(db).register_organization(payload)
    return {
        "organization": OrganizationResponse.model_validate(res["organization"]),
        "company": CompanyResponse.model_validate(res["company"]),
        "hq_branch": BranchResponse.model_validate(res["hq_branch"]),
        "admin_user": res["admin_user"],
    }


@router.get("/current", response_model=OrganizationResponse)
def get_current_organization(
    tenant: TenantContext = Depends(require_permissions("org:read")),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    org = OrganizationService(db).get_organization(tenant)
    return OrganizationResponse.model_validate(org)


@router.patch("/current", response_model=OrganizationResponse)
def update_current_organization(
    payload: OrganizationUpdateRequest,
    tenant: TenantContext = Depends(require_permissions("org:write")),
    db: Session = Depends(get_db),
) -> OrganizationResponse:
    org = OrganizationService(db).update_organization(tenant, payload)
    return OrganizationResponse.model_validate(org)


@router.get("/hierarchy")
def get_organization_hierarchy(
    tenant: TenantContext = Depends(require_permissions("org:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return OrganizationService(db).get_hierarchy_tree(tenant)


@router.get("/companies", response_model=list[CompanyResponse])
def list_companies(
    tenant: TenantContext = Depends(require_permissions("org:read")),
    db: Session = Depends(get_db),
) -> list[CompanyResponse]:
    rows = db.scalars(
        select(Company)
        .where(Company.organization_id == tenant.organization_id, Company.is_deleted.is_(False))
        .order_by(Company.code)
    ).all()
    return [CompanyResponse.model_validate(r) for r in rows]


@router.post("/companies", response_model=CompanyResponse, status_code=status.HTTP_201_CREATED)
def create_company(
    payload: CompanyCreateRequest,
    tenant: TenantContext = Depends(require_permissions("org:write")),
    db: Session = Depends(get_db),
) -> CompanyResponse:
    company = OrganizationService(db).create_company(tenant, payload)
    return CompanyResponse.model_validate(company)


@router.get("/branches", response_model=list[BranchResponse])
def list_branches(
    company_id: uuid.UUID | None = None,
    tenant: TenantContext = Depends(get_current_tenant),
    db: Session = Depends(get_db),
) -> list[BranchResponse]:
    stmt = select(Branch).where(
        Branch.organization_id == tenant.organization_id,
        Branch.is_deleted.is_(False),
    )
    if company_id:
        stmt = stmt.where(Branch.company_id == company_id)
    rows = db.scalars(stmt.order_by(Branch.code)).all()
    return [BranchResponse.model_validate(r) for r in rows]


@router.post("/branches", response_model=BranchResponse, status_code=status.HTTP_201_CREATED)
def create_branch(
    payload: BranchCreateRequest,
    tenant: TenantContext = Depends(require_permissions("org:write")),
    db: Session = Depends(get_db),
) -> BranchResponse:
    branch = OrganizationService(db).create_branch(tenant, payload)
    return BranchResponse.model_validate(branch)

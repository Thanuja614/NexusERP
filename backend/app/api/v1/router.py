"""Top-level v1 REST API router aggregating all domain routers."""

from fastapi import APIRouter

from app.modules.finance.router import router as finance_router
from app.modules.hrm.router import router as hrm_router
from app.modules.iam.router import router as iam_router
from app.modules.organization.fiscal_router import router as org_fiscal_router
from app.modules.organization.router import router as org_router

api_v1_router = APIRouter()
api_v1_router.include_router(iam_router)
api_v1_router.include_router(org_router)
api_v1_router.include_router(org_fiscal_router)
api_v1_router.include_router(hrm_router)
api_v1_router.include_router(finance_router)
